# Sample sessions

Real sessions from the terminal chat (`python app.py`), run with `llama3.1:8b` and hybrid retrieval on 30 November 2026. The text is copied from the terminal. Timings depend on the machine, and the first calls are slower while the model loads.

## 1. Cited answers and a question the documents do not cover

Each answer cites the passage it came from. The last question is not covered by the six documents, so no passages are kept and the agent says so.

```text
You: What is the P1 response time?

  [supervisor] intent = rag (10.6s)

Agent: * The P1 response time is within 15 minutes [Source: sla_policy.md, Section 3].
  [rag_agent] retrieved 4 chunks and answered (15.8s)

You: What does VPN error 809 mean?

  [supervisor] intent = rag (5.5s)

Agent: * VPN error 809 means the tunnel is blocked by a firewall or NAT [Source: vpn_troubleshooting.md, Section 3].
  [rag_agent] retrieved 4 chunks and answered (15.6s)

You: What is the policy for using personal USB drives?

  [supervisor] intent = rag (5.0s)
  [rag_agent] retrieved 0 chunks and answered (20.1s)

Agent: I couldn't find an answer to that in the IT knowledge base. Try rephrasing your question, or contact the Service Desk directly.
```

## 2. Editing a proposed action, then approving it

The request is turned into a ticket proposal with a risk level and an impact summary. The priority is edited from P2 to P1, the card is shown again with the new values, and the ticket is created only after the approval.

```text
You: Open a high-priority ticket for the VPN outage

  [supervisor] intent = action (7.1s)
  [action_planner] prepared create_ticket (7.1s)

Agent: I've prepared a create_ticket request. I need your approval before I run it.

  --- Approval needed ---
  Action : create_ticket
  title       : VPN outage
  description : The VPN is currently down
  priority    : P2
  Risk   : LOW
  Impact : Creates a new P2 ticket titled 'VPN outage' in the service desk queue.
  -----------------------
  Approve? [y] yes  [e] edit  [n] no: e
  Press Enter to keep the current value.
  title [VPN outage]: 
  description [The VPN is currently down]: 
  priority [P2]: p1

  --- Approval needed ---
  Action : create_ticket
  title       : VPN outage
  description : The VPN is currently down
  priority    : P1
  Risk   : LOW
  Impact : Creates a new P1 ticket titled 'VPN outage' in the service desk queue.
  -----------------------
  Approve? [y] yes  [e] edit  [n] no: y
  [tool_executor] finished (0.1s)

Agent: Done. Ticket INC-0006 created with priority P1: VPN outage
```

## 3. Rejecting a high-risk action

A production restart is rated HIGH, and the card states the maintenance window defined in the server restart SOP. Rejecting it cancels the request and changes nothing.

```text
You: Please restart server APP-02 in production because the service is hung

  [supervisor] intent = action (5.8s)
  [action_planner] prepared restart_server (6.6s)

Agent: I've prepared a restart_server request. I need your approval before I run it.

  --- Approval needed ---
  Action : restart_server
  server_name : APP-02
  environment : production
  reason      : the service is hung
  Risk   : HIGH
  Impact : Restarts PRODUCTION server APP-02 and drops active user sessions. SOP-SRV-007 allows production restarts only in the Saturday 22:00 to Sunday 02:00 IST window, or as an approved P1 emergency.
  -----------------------
  Approve? [y] yes  [e] edit  [n] no: n
  [tool_executor] finished (0.0s)

Agent: Okay, I cancelled the restart_server request. Nothing was changed.
```