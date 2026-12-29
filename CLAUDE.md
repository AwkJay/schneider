# Notes for Claude Code

Read HANDOVER.md first: it says what FeederFlex is, how to run and test it on Windows, what is decided and what is open.

- Quote only numbers that the code prints (prototype/docs/RESULTS.md, prototype/docs/feeder_results.txt). Everything in the whole-feeder model is simulated; say so.
- Keep the controller honest: it may use only meter totals, the feeder meter, weather and ratings, never a home's hidden basic share (tests/test_feeder.py checks this).
- After changing the backend, run the tests and the results script, and update RESULTS.md if a headline number moves.
- The GitHub repo belongs to a friend: do not push to it. Hand changes over as a patch (git format-patch from main).
