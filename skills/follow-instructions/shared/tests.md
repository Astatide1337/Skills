# Tests

A test is worth keeping only if it fails when the code breaks in a way someone would notice.

1. For a bug, turn the real failure into a test. Run it on the old code and see it fail, then on the fix and see it pass.
2. When the work is about the tests themselves or a whole module, find where they are missing. A function's CRAP score is complexity² × (1 − coverage)³ + complexity. Above 30, simplify the function or test it first.
3. Prove that the tests catch mistakes. For a small change, break the changed line by hand, see a test fail, and undo it. For logic with several branches, run mutation testing on the changed files only: `mutmut` for Python, Stryker for JavaScript and TypeScript. For each change it made that no test noticed, add a check or say why it does not matter.
4. When a rule must hold for every input, add a property test (Hypothesis, fast-check). When it must hold for every order of events, such as retries, parallel writers, money or permissions, check a model of it with TLC or a proof, then replay the worst case on the real code.
5. Delete a test that covers only code the owner asked to remove. Delete or repair one that cannot fail: it checks nothing, checks only its own mocks, or repeats another test. Break the code it covers to show that. A failing test is not a useless one.
6. Run mutation and coverage tools from a scratch copy, and do not add them to the project unless the owner asks. A property-test library may be added when a kept test needs it. In the reply, name each deleted test with its reason, and say which break the new tests caught.
