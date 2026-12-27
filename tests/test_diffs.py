import pytest

from y2k.diffs import apply_diff, apply_hunks, diff_paths, parse_diff


def test_every_selected_message_has_its_own_diff():
    paths = diff_paths()
    assert len(paths) == 37
    assert all(p.endswith(".") for p in paths)
    assert "kaminski-v/sent_items/2662." in paths
    assert "delainey-d/sent/295." in paths


def test_unknown_path_is_an_error():
    with pytest.raises(KeyError):
        apply_diff("kaminski-v/inbox/999.", b"Date: whatever\n")


def test_apply_preserves_crlf_and_missing_final_newline():
    diff = (
        "--- a/x.\n"
        "+++ b/x.\n"
        "@@ -1,2 +1,2 @@\n"
        "-Date: Mon, 1 Jan 2001 00:00:00 +0000\r\n"
        "+Date: Sat, 1 Jan 1999 00:00:00 +0000\r\n"
        " body line\n"
        "\\ No newline at end of file\n"
    )
    path, hunks = parse_diff(diff)
    assert path == "x."
    out = apply_hunks(
        "Date: Mon, 1 Jan 2001 00:00:00 +0000\r\nbody line",
        hunks,
    )
    assert out == "Date: Sat, 1 Jan 1999 00:00:00 +0000\r\nbody line"


def test_context_mismatch_is_rejected():
    path, hunks = parse_diff("--- a/x.\n+++ b/x.\n@@ -1 +1 @@\n-old\n+new\n")
    assert path == "x."
    with pytest.raises(ValueError):
        apply_hunks("different\n", hunks)
