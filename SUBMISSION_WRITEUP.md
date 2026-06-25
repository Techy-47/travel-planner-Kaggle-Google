# Submission Writeup: ADK Travel Planner Agent

## Problem Statement
When planning travel, users often struggle with fragmented information across weather forecasts, flight prices, hotel bookings, and tourist guides. Large Language Models (LLMs) can help, but they suffer from three key issues:
1. **Lack of Live Information**: Standard LLMs cannot access real-time flight estimates, hotel availability, or weather forecasts.
2. **Security & Privacy Risks**: Prompts may contain personal identifiable information (PII) like emails or phone numbers, and they are susceptible to prompt injection attacks.
3. **Lack of Operational Control**: Travel plans that incur significant financial costs should not be auto-approved; they require corporate or personal approval boundaries.

The **Travel Planner Agent** solves these problems by providing a unified, secure, and resilient travel concierge workflow using the Google Agent Development Kit (ADK).

---

## Solution Architecture

The application implements a structured graph-based workflow where each phase of the request is processed, validated, and enriched:

```mermaid
graph TD
    START([START]) --> Sec[Security Checkpoint]
    
    Sec -- "normal" --> Orch[Orchestrator Agent]
    Sec -- "SECURITY_EVENT" --> SecViol[Security Violation Handler]
    
    Orch --> Check{Post-Orchestrator Check}
    
    Check -- "needs_review" --> HITL[Human Review Interrupt]
    Check -- "auto_approved" --> Final[Final Output]
    
    HITL --> Final
    
    Orch -.-> |AgentTool| ItinAgent[Itinerary Agent]
    Orch -.-> |AgentTool| BudgAgent[Budget Agent]
    
    ItinAgent -.-> |McpToolset| Weather[get_weather_forecast]
    ItinAgent -.-> |McpToolset| Attractions[get_local_attractions]
    BudgAgent -.-> |McpToolset| Flights[get_flight_estimates]
    BudgAgent -.-> |McpToolset| Hotels[get_hotel_options]
```

---

## Concepts Used

This project utilizes the core elements of the **Google Agent Development Kit (ADK 2.0)**:

1. **ADK Workflow**: The entire execution is managed via a state-graph defined using the `Workflow` class in [agent.py](app/agent.py#L202-L214).
2. **LlmAgent**: Three specialized agents (`orchestrator_agent`, `itinerary_agent`, and `budget_agent`) are declared in [agent.py](app/agent.py#L31-L65).
3. **AgentTool**: Used to register sub-agents as tools within the orchestrator in [agent.py](app/agent.py#L64), allowing functional delegation.
4. **MCP Server**: Implemented using FastMCP in [mcp_server.py](app/mcp_server.py), providing real-time data lookup.
5. **Security Checkpoint**: Implemented as a custom function node in [agent.py](app/agent.py#L69-L128) to run pre-routing safety checks.
6. **Agents CLI**: Used to scaffold the project structure, manage local virtual environments, and run tests.

---

## Security Design

The security checkpoint `security_checkpoint` enforces safety and data security before forwarding prompts to the LLMs:
- **PII Scrubbing**: Regex patterns intercept email addresses (`[REDACTED_EMAIL]`) and phone numbers (`[REDACTED_PHONE]`) to ensure user privacy.
- **Prompt Injection Detection**: Scans inputs for known override phrases (e.g. *"ignore previous instructions"*). Requests containing these terms are blocked and routed to the `SECURITY_EVENT` handler.
- **Domain-Specific Rules**: Restricts itineraries for unsafe travel destinations (e.g., *North Korea, Syria, Somalia, Yemen*), preventing the system from producing actionable itineraries for restricted regions.
- **Audit Log**: Outputs a structured JSON audit log for every transaction detailing the safety status, reasons, and redactions.

---

## MCP Server Design

The Model Context Protocol (MCP) server ([mcp_server.py](app/mcp_server.py)) is ran via stdio transport and exposes four tools:
1. `get_weather_forecast(city)`: Fetches a 5-day mock weather outlook to tailor outdoor activity suggestions.
2. `get_local_attractions(city)`: Retrieves high-rating tourist sights.
3. `get_flight_estimates(origin, destination)`: Calculates economy and business ticket prices.
4. `get_hotel_options(city, budget_tier)`: Returns lists of accommodations and price rates based on budget categories.

These tools are isolated via `McpToolset` so that only the `itinerary_agent` can query weather/attractions, and only the `budget_agent` can query flight/hotel estimates.

---

## Human-in-the-Loop (HITL) Flow

To prevent unauthorized budget expenditures, the workflow implements a conditional gate:
- **Rule**: If the estimated trip cost exceeds **$1000 USD**, the workflow automatically halts.
- **Implementation**: The `post_orchestrator_check` node parses the output using regex. If it detects a cost above $1000 or the orchestrator's explicit flag, it routes to the `human_review` node.
- **Resume Mechanism**: The `human_review` node yields a `RequestInput(interrupt_id="approval", ...)` which pauses the engine execution and waits for the user to submit a response (`yes` or `no`). Once provided, the workflow resumes and processes the decision into the final output.

---

## Demo Walkthrough

The project includes three test paths:
1. **Auto-Approved Path**: User requests a low-cost, short trip. The budget returns an estimate under $1000. The post-orchestrator parser detects this and outputs `Travel Plan Status: Auto-Approved` directly.
2. **Review & Approval Path**: User requests a luxury or long-distance trip. The budget exceeds $1000, triggering a workflow pause in the playground. The user approves the trip, completing the plan with status `Approved`.
3. **Security Violation Path**: User inputs a restricted destination or injection prompt. The security checkpoint blocks the query immediately and responds with `Safety Check Blocked`.

---

## Impact / Value Statement

This agent design demonstrates how multi-agent workflows can be deployed safely and robustly. By combining modular agents with an MCP server and wrapping them in a verified, secure state graph with human-in-the-loop controls, it provides a templates-based architecture ready for corporate travel concierge deployment, optimizing both usability and security.
