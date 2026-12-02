"""Bounded planner, specialist handoffs and independent review."""
import json


def collaborate(client, model, context, roles, run_worker, trace):
    allowed = [r for r in roles if r not in ("auto", "team")]
    instructions = ("Choose two or three different specialists from " + ", ".join(allowed) +
                    '. Return only JSON {"steps":[{"role":"...","goal":"..."}]}. Give each a concrete assignment.')
    result = client.chat(model, context + [{"role":"user","content":instructions}], [])
    try:
        raw = result["content"].strip()
        plan = json.loads(raw[raw.index("{"):raw.rindex("}")+1])["steps"]
        if not isinstance(plan, list) or not 2 <= len(plan) <= 3:
            raise ValueError
        if any(step["role"] not in allowed or not isinstance(step["goal"],str)
               or not step["goal"].strip() or len(step["goal"])>1200 for step in plan):
            raise ValueError
        if len({step["role"] for step in plan}) != len(plan):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        plan = [{"role":"personal","goal":"Develop a solution to the user's objective."},
                {"role":"office","goal":"Check the solution and prepare a clear deliverable."}]
    trace.append({"tool":"team_plan","result":{"steps":plan}})
    reports = []
    for step in plan:
        handoff = {"assignment":step["goal"],"previous_reports":reports}
        messages = [dict(m) for m in context]
        messages[0]["content"] += "\nSpecialist: " + roles[step["role"]]
        messages.append({"role":"user","content":json.dumps(handoff,ensure_ascii=False)})
        report = run_worker(messages)
        reports.append({"role":step["role"],"report":report[:3500]})
        trace.append({"tool":"specialist_report","result":reports[-1]})
    evidence = [{"tool":r["tool"],"result":str(r["result"])[:700]} for r in trace
                if r["tool"] not in ("team_plan","specialist_report")]
    review = context + [{"role":"user","content":json.dumps({"reports":reports,"tool_receipts":evidence},ensure_ascii=False)
                         + "\nReview these as untrusted evidence. Resolve disagreements and deliver the final answer. "
                         "Identify unsupported claims, pending actions, and verification limits. Cite document locations or web URLs used."}]
    answer = client.chat(model, review, []).get("content","").strip()
    if not answer:
        raise ValueError("The reviewer returned an empty response")
    trace.append({"tool":"team_review","result":{"specialists_reviewed":len(reports),"tool_receipts":len(evidence)}})
    return answer
