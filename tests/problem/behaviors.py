"""Problems for the settings and buttons tests (``test_learner_behavior.py``): ``{id: (OLX, fields)}``."""

CAPITAL = """
<problem>
  <multiplechoiceresponse>
    <label>What is the capital of France?</label>
    <choicegroup type="MultipleChoice">
      <choice correct="false">London</choice>
      <choice correct="true">Paris</choice>
      <choice correct="false">Berlin</choice>
    </choicegroup>
    <solution><div class="detailed-solution"><p>Paris has been the capital since 987.</p></div></solution>
  </multiplechoiceresponse>
  <demandhint><hint>It is known as the City of Light.</hint><hint>It contains the Eiffel Tower.</hint></demandhint>
</problem>
"""

# The author marked the wrong city as correct.
WRONG_KEY = CAPITAL.replace('"false">London', '"true">London').replace('"true">Paris', '"false">Paris')

# Shows the learner's seed-dependent order of choices.
SHUFFLED = """
<problem>
  <multiplechoiceresponse>
    <label>Pick a number.</label>
    <choicegroup type="MultipleChoice" shuffle="true">
      <choice correct="true">One</choice><choice correct="false">Two</choice><choice correct="false">Three</choice>
      <choice correct="false">Four</choice><choice correct="false">Five</choice><choice correct="false">Six</choice>
    </choicegroup>
  </multiplechoiceresponse>
</problem>
"""

# Bug in xblocks-core#396: a label with formatting reaches screen readers as "Salt &amp; water".
CHEMICAL_LABEL = """
<problem>
  <customresponse>
    <label><b>Salt</b> &amp; water</label>
    <chemicalequationinput size="30"/>
    <answer type="loncapa/python">correct = ['correct']</answer>
  </customresponse>
</problem>
"""

CLARIFICATION = """
<problem>
  <p>Pick a city<clarification>the <b>largest</b> one</clarification>.</p>
  <stringresponse answer="Paris"><label>City</label><textline/></stringresponse>
</problem>
"""

# The grading methods that grade every attempt, not only the last one.
HISTORY_METHODS = ("first_score", "highest_score", "average_score")

BEHAVIORS: dict[str, tuple[str, dict]] = {
    "plain": (CAPITAL, {}),
    "resume": (CAPITAL, {}),
    "hints": (CAPITAL, {}),
    "one_attempt": (CAPITAL, {"max_attempts": 1}),
    "two_attempts": (CAPITAL, {"max_attempts": 2, "showanswer": "after_all_attempts"}),
    "show_always": (CAPITAL, {"showanswer": "always"}),
    "show_never": (CAPITAL, {"showanswer": "never"}),
    "show_answered": (CAPITAL, {"showanswer": "answered"}),
    "show_finished": (CAPITAL, {"showanswer": "finished"}),
    "reset": (CAPITAL, {"show_reset_button": "true"}),
    "no_reset": (CAPITAL, {"show_reset_button": "false"}),
    "save": (CAPITAL, {"max_attempts": 3}),
    "timer": (CAPITAL, {"submission_wait_seconds": 60}),
    "weight": (CAPITAL, {"weight": "5.0"}),
    "results_hidden": (CAPITAL, {"show_correctness": "never"}),
    "first_score": (CAPITAL, {"grading_method": "first_score"}),
    "last_score": (CAPITAL, {"grading_method": "last_score"}),
    "highest_score": (CAPITAL, {"grading_method": "highest_score"}),
    "average_score": (CAPITAL, {"grading_method": "average_score"}),
    "shuffled": (SHUFFLED, {}),
    "rescore": (CAPITAL, {"show_reset_button": "true"}),
    **{f"rescore_key_{method}": (WRONG_KEY, {"grading_method": method}) for method in HISTORY_METHODS},
    # Without a limit on attempts there is no Save button.
    **{
        f"rescore_draft_{method}": (CAPITAL, {"grading_method": method, "max_attempts": 3})
        for method in HISTORY_METHODS
    },
    "staff_reset": (CAPITAL, {}),
    "past_due": (CAPITAL, {"due": "2020-02-01T00:00:00Z", "showanswer": "past_due"}),
    "chemical_label": (CHEMICAL_LABEL, {}),
    "clarification": (CLARIFICATION, {}),
}
