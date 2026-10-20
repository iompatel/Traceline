import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import Navbar from "@/components/Navbar";
import SourceInspectorModal from "@/components/SourceInspectorModal";
import Timeline from "@/components/Timeline";
import { AuthProvider } from "@/context/AuthContext";
import { TimelineEvent } from "@/types";

describe("Frontend Component Tests", () => {
  it("renders Navbar with brand title and MVP badge", () => {
    render(
      <AuthProvider>
        <Navbar activeCaseTitle="Operation Aegis" />
      </AuthProvider>
    );

    expect(screen.getByText("TraceLine")).toBeInTheDocument();
    expect(screen.getByText("MVP")).toBeInTheDocument();
  });

  it("renders SourceInspectorModal with grounded quotation and offsets", () => {
    const mockEvent: TimelineEvent = {
      id: "event-1",
      case_id: "case-1",
      event_type: "financial",
      description: "Marcus Vance transferred $350,000 to Zurich Capital Bank",
      review_status: "pending",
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
      <AuthProvider>
        <Timeline
          events={mockEvents}
          totalDated={1}
          totalUndated={0}
          onReview={async () => {}}
          onFilterChange={() => {}}
        />
      </AuthProvider>
    );

    expect(screen.getByText("Suspect accessed server from IP 192.168.1.50")).toBeInTheDocument();
    expect(screen.getByText("Approximate")).toBeInTheDocument();
    expect(screen.getByText("ACCEPTED")).toBeInTheDocument();
    expect(screen.getByText("Inspect")).toBeInTheDocument();
  });
});
