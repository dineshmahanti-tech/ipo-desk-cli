from scripts.guard_checks import scan_text_for_secrets


def test_guard_blocks_local_user_paths():
    win_hit = scan_text_for_secrets(r'cfg = "C:\Users\alice\secret.json"', "src/example.py")
    assert any("local_user_path" in i for i in win_hit)
    mac_hit = scan_text_for_secrets('cfg = "/Users/alice/secret.json"', "src/example.py")
    assert any("local_user_path" in i for i in mac_hit)
    clean = scan_text_for_secrets('cfg = "docs/data.json"', "src/example.py")
    assert clean == []
