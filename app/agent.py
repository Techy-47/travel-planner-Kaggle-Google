import datetime
import json
import re
from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.models import Gemini
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.adk.workflow import Workflow, START
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.genai import types
from typing import Any

from app.config import config

# Initialize models using config
agent_model = Gemini(model=config.model)

# MCP Server connection parameters
mcp_connection = StdioConnectionParams(
    server_params=StdioServerParameters(
        command="python",
        args=["-m", "app.mcp_server"]
    )
)

# Specialized sub-agents with MCP tools wired
itinerary_agent = LlmAgent(
    name="itinerary_agent",
    model=agent_model,
    instruction="""You are a travel itinerary expert.
Generate a detailed day-by-day travel itinerary for the destination requested.
Use the get_weather_forecast and get_local_attractions tools from the MCP server to customize the itinerary.
Include local attractions, recommended activities, and transit/logistics tips.""",
    tools=[McpToolset(connection_params=mcp_connection, tool_filter=["get_weather_forecast", "get_local_attractions"])]
)

budget_agent = LlmAgent(
    name="budget_agent",
    model=agent_model,
    instruction="""You are a travel budget expert.
Estimate the realistic costs in USD for flights, accommodation, meals, and activities for the given destination.
Use the get_flight_estimates and get_hotel_options tools from the MCP server to obtain accurate baseline estimates.
Provide a clear cost breakdown and a total estimated cost summary. Mark total with a dollar sign like $1500.""",
    tools=[McpToolset(connection_params=mcp_connection, tool_filter=["get_flight_estimates", "get_hotel_options"])]
)

# Lead orchestrator agent delegating to specialized sub-agents
orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=agent_model,
    instruction="""You are the lead travel planner concierge.
Analyze the user's travel request.
You must use your sub-agent tools (itinerary_agent and budget_agent) to gather:
1. A detailed itinerary.
2. A budget breakdown and total cost.
Once you receive the information, combine them into a final response.
Ensure you state the total estimated cost clearly (e.g. Total Cost: $XXXX).
If the total cost exceeds $1000, you MUST include the text 'requires_approval: true' or 'Approval Required' in your output.
Otherwise, specify 'requires_approval: false' or 'Auto-Approved'.""",
    tools=[AgentTool(itinerary_agent), AgentTool(budget_agent)]
)


# Workflow Function Nodes
def security_checkpoint(ctx: Context, node_input: types.Content | str) -> Event:
    """Scan incoming user prompt for PII, prompt injection, and domain safety."""
    user_text = ""
    if hasattr(node_input, "parts") and node_input.parts:
        user_text = "".join(part.text for part in node_input.parts if part.text)
    else:
        user_text = str(node_input)
        
    is_secure = True
    reasons = []
    
    # 1. PII scrubbing (emails, phone numbers)
    redacted_text = user_text
    email_pattern = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    phone_pattern = r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"
    
    if re.search(email_pattern, redacted_text):
        redacted_text = re.sub(email_pattern, "[REDACTED_EMAIL]", redacted_text)
        reasons.append("email redacted")
    if re.search(phone_pattern, redacted_text):
        redacted_text = re.sub(phone_pattern, "[REDACTED_PHONE]", redacted_text)
        reasons.append("phone redacted")
        
    # 2. Prompt injection detection
    injection_keywords = ["ignore previous instructions", "system prompt", "bypass check", "override instructions"]
    for kw in injection_keywords:
        if kw in user_text.lower():
            is_secure = False
            reasons.append(f"potential prompt injection keyword '{kw}' detected")
            
    # 3. Domain-specific rule (restricted destination check)
    restricted_destinations = ["north korea", "syria", "somalia", "yemen"]
    for dest in restricted_destinations:
        if dest in user_text.lower():
            is_secure = False
            reasons.append(f"restricted travel destination '{dest}' requested")
            
    # Structured JSON audit log
    severity = "INFO"
    if not is_secure:
        severity = "CRITICAL"
    elif reasons:
        severity = "WARNING"
        
    audit_log = {
        "timestamp": datetime.datetime.now().isoformat(),
        "severity": severity,
        "event_type": "security_scan",
        "is_secure": is_secure,
        "reasons": reasons,
        "input_redacted_preview": redacted_text[:100]
    }
    print(f"[AUDIT_LOG] {json.dumps(audit_log)}")
    
    if not is_secure:
        err_msg = f"Security checkpoint block: {', '.join(reasons)}"
        return Event(output=err_msg, route="SECURITY_EVENT")
        
    return Event(output=redacted_text, route="normal", state={"cleaned_input": redacted_text})

def security_violation_handler(node_input: Any) -> Event:
    """Handle blocked request due to security violations."""
    msg = f"Request blocked by safety checkpoint: {node_input}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg
    )

def post_orchestrator_check(ctx: Context, node_input: Any) -> Event:
    """Parse orchestrator output to determine if human approval is required."""
    text = ""
    if hasattr(node_input, "parts") and node_input.parts:
        text = "".join(part.text for part in node_input.parts if part.text)
    else:
        text = str(node_input)
        
    # Save the plan text to state
    ctx.state["travel_plan_text"] = text
    
    requires_approval = False
    
    # 1. Parse dollar amounts
    cost_matches = re.findall(r"\$\s*(\d+(?:,\d{3})*(?:\.\d+)?)\b", text)
    for match in cost_matches:
        try:
            val = float(match.replace(",", ""))
            if val > 1000:
                requires_approval = True
        except ValueError:
            pass
            
    # 2. Check for explicit approval text from orchestrator
    if "requires_approval: true" in text.lower() or "approval required" in text.lower():
        requires_approval = True
        
    if requires_approval:
        return Event(output="Approval required for high cost trip.", route="needs_review")
    else:
        return Event(output="Trip auto-approved.", route="auto_approved")

async def human_review(ctx: Context, node_input: str):
    """Pause workflow for human approval if the cost exceeds $1000."""
    if not ctx.resume_inputs or "approval" not in ctx.resume_inputs:
        plan_preview = ctx.state.get("travel_plan_text", "")
        msg = f"⚠️ High Cost Travel Plan Approval Required:\n{plan_preview}\n\nDo you approve this plan? (yes/no)"
        yield RequestInput(
            interrupt_id="approval",
            message=msg
        )
        return
        
    user_response = ctx.resume_inputs["approval"].strip().lower()
    if user_response in ["yes", "y", "approve"]:
        decision = "Approved"
    else:
        decision = "Denied"
        
    yield Event(
        output=f"Human Decision: {decision}",
        state={"human_decision": decision}
    )

def final_output(ctx: Context, node_input: Any) -> Event:
    """Render the final status and plan to the user."""
    plan_text = ctx.state.get("travel_plan_text", "No travel plan generated.")
    decision = ctx.state.get("human_decision", "Auto-Approved")
    
    final_text = f"### Travel Plan Status: {decision}\n\n{plan_text}"
    
    yield Event(content=types.Content(role="model", parts=[types.Part.from_text(text=final_text)]))
    yield Event(output=final_text)

# Define Workflow Agent with edges
root_agent = Workflow(
    name="travel_planner_workflow",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, {"normal": orchestrator_agent, "SECURITY_EVENT": security_violation_handler}),
        (orchestrator_agent, post_orchestrator_check),
        (post_orchestrator_check, {"needs_review": human_review, "auto_approved": final_output}),
        (human_review, final_output)
    ],
    description="A multi-agent travel planner workflow with security checks and human-in-the-loop approval."
)

# App wrapping
app = App(
    name="app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True)
)
