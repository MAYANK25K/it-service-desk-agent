from langchain_core.messages import HumanMessage

from agents import action_planner
from agents.action_planner import ActionPlan, detect_environment, normalize_plan


def restart_plan(server="web-01", environment="production"):
    return ActionPlan(
        tool_name="restart_server",
        server_name=server,
        environment=environment,
        reason="the service is hung",
    )


def env_of(*texts):
    messages = [HumanMessage(content=t) for t in texts]
    plan = normalize_plan(restart_plan(), messages)
    return plan.environment


def case_plain_production_is_production():
    return detect_environment("restart prod server web-01 because it is hung") == "production"


def case_plain_non_production_is_non_production():
    return detect_environment("restart the staging server web-01 because it is hung") == "non-production"


def case_non_production_wording_is_not_read_as_production():
    return detect_environment("restart web-01 in non-production because it is hung") == "non-production"


def case_production_with_test_in_the_same_message_is_unclear():
    text = "restart the production server web-01 because the test suite hangs"
    return detect_environment(text, text) is None


def case_production_with_qa_in_the_same_message_is_unclear():
    text = "restart production server web-01, the QA team reports it is down"
    return detect_environment(text, text) is None


def case_latest_message_decides_over_older_dev_mention():
    older = "We restarted dev-box earlier."
    latest = "Now restart web-01 in production because it is hung"
    return env_of(older, latest) == "production"


def case_unclear_message_then_clear_answer_resolves():
    first = "restart the production server web-01 because the test suite hangs"
    second = "production"
    return env_of(first, second) == "production"


def case_no_environment_words_gives_none():
    return env_of("restart web-01 because it is hung") is None


def case_model_cannot_choose_the_environment():
    # The model says production, the user's text says staging: the text wins.
    messages = [HumanMessage(content="restart the staging server web-01 because it is hung")]
    return normalize_plan(restart_plan(environment="production"), messages).environment == "non-production"


def case_unclear_environment_asks_instead_of_proposing():
    # Both kinds in one message: the planner must ask, not propose a restart.
    original = action_planner.plan_action
    action_planner.plan_action = lambda messages, docs: restart_plan()
    try:
        messages = [HumanMessage(content="restart the production server web-01 because the test suite hangs")]
        result = action_planner.prepare_action(messages, [])
    finally:
        action_planner.plan_action = original
    return "action" not in result and "environment" in result.get("question", "")


CASES = [
    ("Plain production is production", case_plain_production_is_production),
    ("Plain staging is non-production", case_plain_non_production_is_non_production),
    ("'non-production' is not read as production", case_non_production_wording_is_not_read_as_production),
    ("Production plus 'test' in one message is unclear", case_production_with_test_in_the_same_message_is_unclear),
    ("Production plus 'QA' in one message is unclear", case_production_with_qa_in_the_same_message_is_unclear),
    ("The latest message beats an older dev mention", case_latest_message_decides_over_older_dev_mention),
    ("An unclear message followed by 'production' resolves", case_unclear_message_then_clear_answer_resolves),
    ("No environment words gives none", case_no_environment_words_gives_none),
    ("The model cannot override the user's text", case_model_cannot_choose_the_environment),
    ("An unclear environment makes the planner ask", case_unclear_environment_asks_instead_of_proposing),
]


def main() -> None:
    passed = 0
    for name, case in CASES:
        ok = case()
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"\nPassed {passed}/{len(CASES)}")


if __name__ == "__main__":
    main()