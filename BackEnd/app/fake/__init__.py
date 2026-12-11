"""FAKE_DATA mode: the API answers with in-memory fake data, no database needed.

Meant for front-end development and tests. Same routes and schemas as the real API
(checked by tests/test_fake_api.py); state is lost on restart or POST /fake/reset.
"""
