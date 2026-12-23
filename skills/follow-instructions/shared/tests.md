# Tests

A test is worth keeping only if it fails when the code breaks in a way someone would notice.

1. For a bug, turn the real failure into a test. Run it on the old code and see it fail, then on the fix and see it pass.
2. When the work is about the tests themselves or a whole module, find where they are missing. A function's CRAP score is complexity² × (1 − coverage)³ + complexity. Above 30, simplify the function or test it first.
3. Prove that the tests catch mistakes. List every rule in the code they cover: each limit, price and condition. Test each limit on both sides and well past it. Then remove the rules one at a time in a scratch copy: drop the limit, the condition, the rounding. A test must fail each time. Changing only a rule's number is not enough.
4. When a break goes unnoticed, a test is missing. Add it and run the same break again; never swap it for an easier one. For larger code, also run a mutation tool on the files concerned: `mutmut` for Python, Stryker for JavaScript and TypeScript. These tools skip some breaks, such as removing a limit, so a full score does not replace step 3.
5. When a rule must hold for every input, add a property test (Hypothesis, fast-check). When it must hold for every order of events, such as retries, parallel writers, money or permissions, check a model of it with TLC or a proof, then replay the worst case on the real code.
6. Delete a test that covers only code the owner asked to remove. Delete or repair one that cannot fail: it checks nothing, checks only its own mocks, or repeats another test. Break the code it covers to show that. A failing test is not a useless one.
7. Run mutation and coverage tools from a scratch copy, and do not add them to the project unless the owner asks. A property-test library may be added when a kept test needs it. In the reply, name each deleted test with its reason, and say which break the new tests caught.
