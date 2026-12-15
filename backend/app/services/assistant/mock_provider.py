
from app.services.assistant.base import (
    AssistantAnswer,
    AssistantContext,
    AssistantProvider,
)

DAY_LABELS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _join(items: list[str], fallback: str = "") -> str:
    return fallback if not items else ", ".join(items)


def _source(context: AssistantContext, label: str) -> str:
    if context.analytics and context.analytics.get("is_mock"):
        return f"{label} (mock data)"
    return label


class MockAssistantProvider(AssistantProvider):
    """Deterministic, evidence-based assistant used when no LLM is configured.

    It only reasons over stored organization data and clearly reports missing data.
    It is not an LLM and is labeled as mock in the API and UI.
    """

    name = "mock-evidence"
    is_mock = True
    data_note = (
        "Answers are generated locally from stored organization data with transparent rules. "
        "No external AI model is called and missing data is reported explicitly."
    )

    def answer(self, question: str, context: AssistantContext) -> AssistantAnswer:
        text = question.lower()
        gaps = list(context.data_gaps)
        evidence: list[dict[str, str]] = []
        actions: list[str] = []
        business = context.industry or "your business"

        trend_lines: list[str] = []
        for trend in context.trends[:4]:
            trend_lines.append(
                f"- {trend['name']} on {trend['platform']} "
                f"({trend['direction'].lower()}, score {trend['score']:.0f}/100)"
            )
            evidence.append(
                {
                    "label": f"Trend: {trend['name']}",
                    "value": (
                        f"{trend['category'].lower()} · {trend['direction'].lower()} · "
                        f"score {trend['score']:.0f}/100 · confidence {trend['confidence']:.2f}"
                    ),
                    "source": _source(context, "Trend intelligence"),
                }
            )

        analytics = context.analytics or {}
        totals = analytics.get("totals") or {}
        platform_lines: list[str] = []
        for platform_row in analytics.get("platforms", [])[:4]:
            rate = platform_row.get("engagement_rate")
            platform_lines.append(
                f"- {platform_row['platform']}: {platform_row['totals'].get('engagements') or 0} "
                f"engagements"
                + (f", {rate:.2f}% engagement rate" if rate is not None else ", rate unavailable")
            )
            evidence.append(
                {
                    "label": f"{platform_row['platform']} performance",
                    "value": (
                        f"{platform_row['post_count']} posts · "
                        f"{platform_row['totals'].get('reach')} reach · "
                        f"{platform_row['totals'].get('engagements')} engagements"
                    ),
                    "source": _source(context, "Analytics"),
                }
            )

        best_slots = (context.best_times or {}).get("slots", [])[:4]
        best_lines = [
            f"- {DAY_LABELS[slot['day_of_week']]} {slot['hour']:02d}:00 on {slot['platform']} "
            f"(score {slot['score']:.0f}/100, basis: {slot['basis'].replace('_', ' ')})"
            for slot in best_slots
        ]
        for slot in best_slots[:3]:
            evidence.append(
                {
                    "label": f"{slot['platform']} recommended slot",
                    "value": (
                        f"{DAY_LABELS[slot['day_of_week']]} {slot['hour']:02d}:00 · "
                        f"score {slot['score']:.0f}/100 · basis {slot['basis']}"
                    ),
                    "source": _source(context, "Posting-time recommendations"),
                }
            )

        if totals.get("reach") is not None or totals.get("engagements") is not None:
            evidence.append(
                {
                    "label": "Period totals",
                    "value": (
                        f"reach {totals.get('reach')} · engagements {totals.get('engagements')} · "
                        f"clicks {totals.get('clicks')}"
                    ),
                    "source": _source(context, "Analytics"),
                }
            )

        if "hashtag" in text:
            hashtag_trends = [t for t in context.trends if t["category"] == "HASHTAG"]
            if hashtag_trends:
                tags = ", ".join(f"#{t['name'].replace(' ', '')}" for t in hashtag_trends[:6])
                content = (
                    f"Your trend data currently surfaces these hashtag opportunities for "
                    f"{business}: {tags}. Use two to four relevant tags per post rather than "
                    "stuffing every tag. Relevance beats volume."
                )
                actions.append("Open Trend Intelligence to inspect each hashtag's momentum.")
            else:
                content = (
                    "There are no hashtag trend records for your organization yet, so I cannot "
                    "recommend hashtags from evidence. Refresh trend intelligence first."
                )
                gaps.append("No hashtag trend records are stored for this organization.")
                actions.append("Run a trend refresh from the Trend Intelligence page.")

        elif any(word in text for word in ("best time", "when should", "what time", "schedule")):
            if best_slots:
                content = (
                    "Based on the data available to me, these are the strongest posting windows:\n"
                    + "\n".join(best_lines)
                    + "\nThese are statistical recommendations, not a guarantee of reach or "
                    "virality. Validate them against your own publishing history as it grows."
                )
                if not (context.best_times or {}).get("data_sufficient"):
                    content += (
                        "\nHistorical post performance is still limited, so some slots rely on "
                        "audience activity or transparent rules."
                    )
            else:
                content = (
                    "I do not have posting-time evidence yet. Connect an account, publish a few "
                    "posts, and refresh analytics so I can rank times by real performance."
                )
                gaps.append("No posting-time recommendations are available yet.")
            actions.append("Open the publishing calendar and schedule the next post in a top slot.")

        elif "trend" in text:
            if trend_lines:
                content = (
                    f"These are the strongest current trend signals relevant to {business}:\n"
                    + "\n".join(trend_lines)
                    + "\nPick one rising signal that matches your product and audience, then "
                    "create a platform-specific variant rather than copying the same post "
                    "everywhere."
                )
                actions.append("Refresh trends, then generate an ad variant for the best platform.")
            else:
                content = (
                    "No trend records are available for this organization yet, so I cannot "
                    "recommend trends without inventing data. Refresh trend intelligence first."
                )
                gaps.append("No trend records are available for this organization.")
                actions.append("Open Trend Intelligence and refresh trends.")

        elif any(word in text for word in ("poor", "poorly", "underperform", "why did", "worst")):
            weak = context.weak_posts or []
            if weak:
                lines = [
                    f"- {post['headline']} on {post['platform']}: "
                    f"{post['engagements']} engagements"
                    + (
                        f", {post['engagement_rate']:.2f}% rate"
                        if post.get("engagement_rate") is not None
                        else ", rate unavailable"
                    )
                    for post in weak[:3]
                ]
                for post in weak[:3]:
                    evidence.append(
                        {
                            "label": f"Underperforming post: {post['headline']}",
                            "value": (
                                f"{post['engagements']} engagements · reach {post.get('reach')} · "
                                f"platform {post['platform']}"
                            ),
                            "source": _source(context, "Post analytics"),
                        }
                    )
                content = (
                    "The weakest published posts in your current data are:\n"
                    + "\n".join(lines)
                    + "\nCompare their hooks, first lines, and posting times with your top posts. "
                    "With this sample size, treat this as a hypothesis rather than a proven cause."
                )
                if not context.top_posts:
                    gaps.append("No top-performing posts are available for comparison yet.")
            else:
                content = (
                    "I cannot explain underperformance yet because no published post has stored "
                    "analytics. Publish with mock or live providers and refresh analytics first."
                )
                gaps.append("No per-post performance data is available.")
            actions.append("Review underperforming posts in Analytics and test a new hook.")

        elif any(word in text for word in ("network", "platform", "engagement")):
            if platform_lines:
                best_platform = max(
                    analytics.get("platforms", []),
                    key=lambda row: (
                        row.get("engagement_rate") or 0,
                        row.get("totals", {}).get("engagements") or 0,
                    ),
                )
                content = (
                    "Cross-platform comparison from your stored analytics:\n"
                    + "\n".join(platform_lines)
                    + f"\n{best_platform['platform']} currently has the strongest measured "
                    "engagement signal. Check that the comparison uses similar definitions before "
                    "shifting budget or effort."
                )
            else:
                content = (
                    "No cross-platform analytics are stored yet. Connect accounts and ingest "
                    "analytics so I can compare networks without guessing."
                )
                gaps.append("No platform analytics are available.")
            actions.append("Open Analytics and compare engagement rates by platform.")

        elif any(word in text for word in ("advertise", "promote", "today", "product", "sell")):
            focus = context.trends[0] if context.trends else None
            platform = context.connected_platforms[0] if context.connected_platforms else None
            slot = best_slots[0] if best_slots else None
            focus_text = (
                f"The strongest current signal is {focus['name']} on {focus['platform']}."
                if focus
                else "No trend signal is available, so choose a product you already know converts."
            )
            platform_text = (
                f"Your connected platform is {platform}."
                if platform
                else "No account is connected yet."
            )
            slot_text = (
                f"A recommended window is {DAY_LABELS[slot['day_of_week']]} at "
                f"{slot['hour']:02d}:00."
                if slot
                else "No posting-time recommendation is available yet."
            )
            content = (
                f"For {business}, focus today on one clear offer with a single call to action. "
                f"{focus_text} {platform_text} {slot_text} Generate a platform-specific draft, "
                "edit it, approve it, and only then schedule it."
            )
            actions.extend(
                [
                    "Open the Ad Studio and generate a draft for the recommended platform.",
                    "Review the caption and CTA before approval.",
                ]
            )

        elif any(
            word in text for word in ("this week", "content plan", "content should", "calendar")
        ):
            ideas: list[str] = []
            if context.trends:
                for trend in context.trends[:3]:
                    ideas.append(
                        f"- {trend['category'].title()} post around '{trend['name']}' on "
                        f"{trend['platform']}"
                    )
            if context.campaigns:
                campaign = context.campaigns[0]
                ideas.append(
                    f"- Support campaign '{campaign['name']}' ({campaign['status'].lower()}) "
                    f"ending {campaign['end_date']}"
                )
            if not ideas:
                ideas.append("- Publish one product story and one behind-the-scenes post")
            content = (
                "A conservative content plan from available evidence:\n"
                + "\n".join(ideas[:4])
                + "\nKeep one educational post, one product post, and one community post. "
                "Use the recommended posting windows and review results weekly."
            )
            actions.append("Create a campaign to group this week's posts and track results.")

        else:
            summary_parts = []
            if trend_lines:
                summary_parts.append("Trends:\n" + "\n".join(trend_lines))
            if platform_lines:
                summary_parts.append("Analytics:\n" + "\n".join(platform_lines))
            if best_lines:
                summary_parts.append("Posting times:\n" + "\n".join(best_lines))
            if summary_parts:
                content = (
                    "Here is what your stored evidence supports right now:\n\n"
                    + "\n\n".join(summary_parts)
                    + "\n\nAsk me about trends, hashtags, posting times, underperformance, "
                    "platform comparisons, or what to advertise."
                )
            else:
                content = (
                    "I do not have enough stored data to give a grounded recommendation yet. "
                    "Complete your business profile, connect a social account, refresh trends, "
                    "publish a post, and ingest analytics. Once that exists I can answer with "
                    "evidence instead of guesses."
                )
                gaps.append("No trends, analytics, or published content are available.")
            actions.append("Complete the setup checklist on the dashboard.")
            actions.append("Refresh trends and analytics after connecting an account.")

        if context.campaigns:
            evidence.append(
                {
                    "label": "Campaigns",
                    "value": ", ".join(
                        f"{campaign['name']} ({campaign['status']})"
                        for campaign in context.campaigns[:3]
                    ),
                    "source": "Campaign management",
                }
            )
        if not context.top_posts:
            gaps.append("No top-performing post comparison is available yet.")

        unique_gaps = list(dict.fromkeys(gaps))
        unique_actions = list(dict.fromkeys(actions))
        return AssistantAnswer(
            content=content,
            evidence=evidence[:12],
            data_gaps=unique_gaps[:8],
            suggested_actions=unique_actions[:5],
        )


__all__ = ["MockAssistantProvider"]
