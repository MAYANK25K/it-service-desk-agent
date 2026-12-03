import tempfile
from pathlib import Path

from langchain_core.messages import HumanMessage

from agents import action_planner, tools
from agents.action_planner import PLACEHOLDER_PATTERN, ActionPlan


def is_placeholder(text):
    return PLACEHOLDER_PATTERN.search(text) is not None


def case_model_template_in_square_brackets_is_caught():
    return is_placeholder("[insert ticket title]") and is_placeholder("[Insert description here]")


def case_angle_and_curly_templates_are_caught():
    return is_placeholder("<insert description>") and is_placeholder("{name}")


def case_title_and_description_labels_are_caught():
    return is_placeholder("[Ticket Title]") and is_placeholder("[description of the issue]")


def case_tbd_is_caught():
    return is_placeholder("Server: TBD") and is_placeholder("[TBD]")


def case_ordinary_bracket_tag_is_not_a_placeholder():
    return not is_placeholder("[VPN] Error 809 on remote access")


def case_ordinary_word_insert_is_not_a_placeholder():
    return not is_placeholder("Printer jams when paper is inserted") and not is_placeholder(
        "Insert USB drive policy question"
    )


def case_empty_and_plain_text_are_not_placeholders():
    return not is_placeholder("") and not is_placeholder("Laptop will not boot after the update")


def ask_or_act(title, description, user_text):
    original = action_planner.plan_action
    action_planner.plan_action = lambda messages, docs: ActionPlan(
        tool_name="create_ticket", title=title, description=description, priority="P3"
    )
    try:
        return action_planner.prepare_action([HumanMessage(content=user_text)], [])
    finally:
        action_planner.plan_action = original


def case_ticket_with_bracket_tag_is_proposed():
    result = ask_or_act(
        "[VPN] Error 809 on remote access",
        "VPN error 809 for remote staff since this morning",
        "open a ticket for the VPN 809 error",
    )
    return "action" in result


def case_ticket_with_the_word_insert_is_proposed():
    result = ask_or_act(
        "Printer jams on paper insert",
        "The office printer jams whenever paper is inserted",
        "open a ticket, the printer jams",
    )
    return "action" in result


def case_ticket_with_a_template_is_not_proposed():
    result = ask_or_act(
        "[insert ticket title]",
        "[insert description of the issue]",
        "go ahead and open a ticket for that",
    )
    return "action" not in result and "question" in result


CASES = [
    ("Square-bracket templates are caught", case_model_template_in_square_brackets_is_caught),
    ("Angle and curly templates are caught", case_angle_and_curly_templates_are_caught),
    ("Title and description labels are caught", case_title_and_description_labels_are_caught),
    ("TBD is caught", case_tbd_is_caught),
    ("An ordinary [VPN] tag is not a placeholder", case_ordinary_bracket_tag_is_not_a_placeholder),
    ("The word 'insert' is not a placeholder", case_ordinary_word_insert_is_not_a_placeholder),
    ("Plain text and empty text are fine", case_empty_and_plain_text_are_not_placeholders),
    ("A ticket with a [VPN] tag is proposed", case_ticket_with_bracket_tag_is_proposed),
    ("A ticket that mentions 'insert' is proposed", case_ticket_with_the_word_insert_is_proposed),
    ("A ticket made of templates is not proposed", case_ticket_with_a_template_is_not_proposed),
]


def main() -> None:
    tools.OPS_DB = Path(tempfile.mkdtemp()) / "placeholder_check.db"
    passed = 0
    for name, case in CASES:
        ok = case()
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"\nPassed {passed}/{len(CASES)}")


if __name__ == "__main__":
    main()
