# Tests

A test is worth keeping only if it fails when the code breaks in a way someone would notice.

1. For a bug, turn the real failure into a test. Run it on the old code and see it fail, then on the fix and see it pass.
2. When the work is about the tests themselves or a whole module, find where they are missing. A function's CRAP score is complexity² × (1 − coverage)³ + complexity. Above 30, simplify the function or test it first.
3. Prove that the tests catch mistakes. For Python, use `break_rules.py`; its path is in the shared steps on the first page of this skill. From the project root, run `python <that path> fees.py -- python -m unittest`, with the code file (not its test) before `--` and your test command after it. It removes conditions, limits, rounding and numbers in a copy of the project, one at a time, and lists the breaks that no test noticed. In other languages use a mutation tool, such as Stryker for JavaScript and TypeScript, and drop each limit, condition and rounding by hand.
4. Each break that no test noticed is a missing test. Add it and run the same check again, until nothing is left that matters. Never swap a break for an easier one, and report what is still unnoticed.
5. When a rule must hold for every input, add a property test (Hypothesis, fast-check). When it must hold for every order of events, such as retries, parallel writers, money or permissions, check a model of it with TLC or a proof, then replay the worst case on the real code.
6. Delete a test that covers only code the owner asked to remove. Delete or repair one that cannot fail: it checks nothing, checks only its own mocks, or repeats another test. Break the code it covers to show that. A failing test is not a useless one.
7. Run mutation and coverage tools from a scratch copy, and do not add them to the project unless the owner asks. A property-test library may be added when a kept test needs it. Name each deleted test with its reason in the reply. In a PR description, write one line per file: `Removed test: <path>: <why>`. Also say which break the new tests caught.
