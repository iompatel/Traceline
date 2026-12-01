import React from "react";
import { describe, it, expect } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import Navbar from "@/components/Navbar";
import SourceInspectorModal from "@/components/SourceInspectorModal";
import Timeline from "@/components/Timeline";
import { AuthProvider } from "@/context/AuthContext";
import { LanguageProvider } from "@/lib/i18n";
import { TimelineEvent } from "@/types";
import PasswordInput from "@/components/PasswordInput";
import ConfirmDialog from "@/components/ConfirmDialog";

describe("Frontend Component Tests", () => {
  it("renders Navbar with brand title and version badge", () => {
    render(
      <LanguageProvider>
        <AuthProvider>
          <Navbar activeCaseTitle="Operation Aegis" />
        </AuthProvider>
      </LanguageProvider>
    );

    expect(screen.getByText("TraceLine")).toBeInTheDocument();
    expect(screen.getByText("v1.0")).toBeInTheDocument();
  });

  it("renders SourceInspectorModal with grounded quotation and offsets", () => {
    const mockEvent: TimelineEvent = {
      id: "event-1",
      case_id: "case-1",
      event_type: "financial",
      description: "Marcus Vance transferred $350,000 to Zurich Capital Bank",
      review_status: "pending",
      approval_status: "not_ready",
      confidence: 0.85,
      is_inferred: false,
      extraction_method: "linguistic_action_rule_v1",
      extraction_version: "1.0",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      times: [
        {
          id: "t-1",
          original_time_expression: "10:30 AM",
          normalized_start: "2024-10-15T14:30:00Z",
          normalized_end: "2024-10-15T14:30:00Z",
          timezone: "UTC",
          precision: "exact",
          normalization_status: "resolved",
        },
      ],
      sources: [
        {
          id: "s-1",
          evidence_id: "ev-1",
          page_number: 1,
          message_identifier: "doc.txt",
          start_offset: 120,
          end_offset: 240,
          source_quote: "Around 10:30 AM, Marcus Vance transferred $350,000 to Zurich Capital Bank.",
        },
      ],
      entities: [
        {
          entity_id: "ent-1",
          entity_type: "PERSON",
          canonical_label: "Marcus Vance",
          relationship: "participant",
        },
      ],
    };

    render(<SourceInspectorModal event={mockEvent} onClose={() => {}} />);

    expect(screen.getByRole("dialog", { name: "Evidence Source Inspector" })).toBeInTheDocument();
    expect(screen.getByText("Evidence Source Inspector")).toBeInTheDocument();
    expect(
      screen.getByText(
        "“Around 10:30 AM, Marcus Vance transferred $350,000 to Zurich Capital Bank.”"
      )
    ).toBeInTheDocument();
    expect(screen.getByText("120")).toBeInTheDocument();
    expect(screen.getByText("240")).toBeInTheDocument();
  });

  it("renders Timeline with precision pills and event details", () => {
    const mockEvents: TimelineEvent[] = [
      {
        id: "event-1",
        case_id: "case-1",
        event_type: "cyber_access",
        description: "Suspect accessed server from IP 192.168.1.50",
        review_status: "accepted",
        approval_status: "approved",
        confidence: 0.91,
        is_inferred: false,
        extraction_method: "rule_v1",
        extraction_version: "1.0",
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
        times: [
          {
            id: "t-1",
            original_time_expression: "around 9:00 AM",
            normalized_start: "2024-10-15T13:00:00Z",
            normalized_end: "2024-10-15T13:00:00Z",
            timezone: "UTC",
            precision: "approximate",
            normalization_status: "approximate_estimate",
          },
        ],
        sources: [
          {
            id: "s-1",
            evidence_id: "ev-1",
            page_number: 1,
            message_identifier: "log.txt",
            start_offset: 0,
            end_offset: 50,
            source_quote: "Suspect accessed server from IP 192.168.1.50.",
          },
        ],
        entities: [],
      },
    ];

    render(
      <LanguageProvider>
        <AuthProvider>
          <Timeline
            caseId="case-1"
            events={mockEvents}
            totalDated={1}
            totalUndated={0}
            onReview={async () => {}}
            onFilterChange={() => {}}
            canReview={false}
            canCollaborate={false}
          />
        </AuthProvider>
      </LanguageProvider>
    );

    expect(screen.getByText("Suspect accessed server from IP 192.168.1.50")).toBeInTheDocument();
    expect(screen.getByText("Approximate")).toBeInTheDocument();
    expect(screen.getByText("ACCEPTED")).toBeInTheDocument();
    expect(screen.getByText("Inspect")).toBeInTheDocument();
  });

  it("exposes password visibility state accessibly", () => {
    render(<PasswordInput aria-label="Password" />);
    const input = screen.getByLabelText("Password");
    const toggle = screen.getByRole("button", { name: "Show password" });
    expect(input).toHaveAttribute("type", "password");
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(toggle);
    expect(input).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: "Hide password" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
  });

  it("renders destructive confirmation as an alert dialog", () => {
    render(
      <ConfirmDialog
        title="Delete evidence?"
        description="This cannot be undone."
        onConfirm={() => {}}
        onCancel={() => {}}
      />
    );
    expect(screen.getByRole("alertdialog", { name: "Delete evidence?" })).toBeInTheDocument();
    expect(screen.getByText("This cannot be undone.")).toBeInTheDocument();
  });
});
