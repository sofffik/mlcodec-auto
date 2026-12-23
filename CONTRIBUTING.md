# Contributing

The most useful report is a table on which the program prints a wrong law or misses a plain one: open an issue with the smallest piece of the table that shows it, the version, and the formula you expected.

Changes to the code: every rule of the judge exists twice, in `mlcodec_auto/_engine.py` and in `src_c/fdlj.cpp`, and `tests/test_same.py` compares them. Run all files in `tests/` after a change.
Contributions need a written agreement that they may also be distributed under commercial licences; see [LICENSE.md](LICENSE.md).
