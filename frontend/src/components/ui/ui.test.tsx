import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Library } from "lucide-react";
import { describe, expect, it, vi } from "vitest";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Badge, Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input } from "@/components/ui/Field";
import { Spinner } from "@/components/ui/Spinner";

describe("Badge", () => {
  it("renders its content with the requested tone class", () => {
    render(<Badge tone="success">Approved</Badge>);
    const badge = screen.getByText("Approved");
    expect(badge).toBeInTheDocument();
    expect(badge.className).toContain("emerald");
  });
});

describe("Card", () => {
  it("merges custom classes with the base card class", () => {
    render(<Card className="p-5">Body</Card>);
    const card = screen.getByText("Body");
    expect(card.className).toContain("card");
    expect(card.className).toContain("p-5");
  });
});

describe("Alert", () => {
  it("renders a title and body copy", () => {
    render(
      <Alert kind="error" title="Could not load">
        Try again later.
      </Alert>,
    );
    expect(screen.getByText("Could not load")).toBeInTheDocument();
    expect(screen.getByText("Try again later.")).toBeInTheDocument();
  });

  it("has an accessible error styling hook", () => {
    const { container } = render(<Alert kind="error">Failure</Alert>);
    expect(container.firstChild).toHaveProperty("className");
    expect(String((container.firstChild as HTMLElement).className)).toContain("rose");
  });
});

describe("EmptyState", () => {
  it("shows title, description and action", () => {
    render(
      <EmptyState
        icon={Library}
        title="No approved content found"
        description="Approve variations in the studio."
        action={<button type="button">Open studio</button>}
      />,
    );
    expect(screen.getByText("No approved content found")).toBeInTheDocument();
    expect(screen.getByText("Approve variations in the studio.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open studio" })).toBeInTheDocument();
  });
});

describe("Button", () => {
  it("fires its click handler", async () => {
    const onClick = vi.fn();
    const user = userEvent.setup();
    render(<Button onClick={onClick}>Save changes</Button>);
    await user.click(screen.getByRole("button", { name: "Save changes" }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("disables itself while loading", () => {
    render(<Button loading>Publishing</Button>);
    const button = screen.getByRole("button", { name: /Publishing/ });
    expect(button).toBeDisabled();
  });
});

describe("Input", () => {
  it("associates the label with the field and surfaces errors", () => {
    render(<Input label="Campaign name" error="Name is required" defaultValue="" />);
    const input = screen.getByLabelText("Campaign name");
    expect(input).toBeInTheDocument();
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("Name is required")).toBeInTheDocument();
  });
});

describe("Spinner", () => {
  it("renders an animated indicator", () => {
    const { container } = render(<Spinner />);
    expect(container.querySelector("svg")).not.toBeNull();
  });
});
