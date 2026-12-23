# Security

`decompress` reads bytes that may come from a stranger, and its core is written in C. Damaged blobs are part of the tests (`tests/test_rules_damage.py`, `tests/test_forms.py`); `max_bytes` limits the size of the result.
If you find input that crashes the program or makes it read or write outside its memory, please report it privately on GitHub (tab "Security", "Report a vulnerability"); if that button is missing, open an issue that says only that you have found something, without the details.
