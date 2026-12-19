"""Edge cases from docs/04-edge-cases.md marked T. Run: python -m pytest -q  (or python tests/test_edge_cases.py)
All values are synthetic."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from zeroleak import Vault, VaultExpired, protect
from zeroleak.align import locate, merge
from zeroleak.audit import check_row
from zeroleak.filters import keep_model_span
from zeroleak.model import build_prompt
from zeroleak.metrics import evaluate
from zeroleak.model import LlamaServerModel, chunk_text, parse_output
from zeroleak.scanner import scan, verhoeff_digit, verhoeff_ok
from zeroleak.taxonomy import Span

BASE = "23456789012"
AADHAAR = BASE + verhoeff_digit(BASE)                     # valid synthetic Aadhaar
BAD = BASE + str((int(AADHAAR[-1]) + 1) % 10)             # same digits, checksum broken
fmt = lambda d: f"{d[:4]} {d[4:8]} {d[8:]}"


class FakeModel:
    """Returns every known value that appears in the chunk (stands in for the fine-tuned SLM)."""
    def __init__(self, known: dict):
        self.known, self.calls = known, 0

    def __call__(self, chunk):
        self.calls += 1
        return [{"text": v, "type": t} for v, t in self.known.items() if v.lower() in chunk.lower()]


def found(text, typ=None):
    return [(text[s.start:s.end], s.type) for s in scan(text) if typ in (None, s.type)]


def masked_values(text, **kw):
    r = protect(text, **kw)
    return r, {text[s.start:s.end] for s in r.spans}


# ---------- A. Indian IDs ----------
def test_A1_aadhaar_spaced_and_hyphenated():
    assert verhoeff_ok(AADHAAR)
    for v in (fmt(AADHAAR), AADHAAR[:4] + "-" + AADHAAR[4:8] + "-" + AADHAAR[8:], AADHAAR):
        assert (v, "GOV_ID") in found(f"id {v} done")


def test_A2_order_id_not_masked():
    assert not found(f"Order #{BAD} shipped", "GOV_ID")


def test_A3_context_word_overrides_checksum():
    assert (fmt(BAD), "GOV_ID") in found(f"Aadhaar no: {fmt(BAD)}")


def test_A5_A6_pan():
    assert ("ABCPE1234F", "GOV_ID") in found("PAN ABCPE1234F")
    assert not found("code ABCXE1234F", "GOV_ID")


def test_A7_gstin_is_one_span():
    assert found("GSTIN 27ABCPE1234F1Z5.", "GOV_ID") == [("27ABCPE1234F1Z5", "GOV_ID")]


def test_A8_A9_ifsc_upi_vs_email():
    f = found("IFSC HDFC0001234, pay ravi.k@okaxis or mail ravi@gmail.com")
    assert ("HDFC0001234", "FINANCIAL_ID") in f and ("ravi.k@okaxis", "FINANCIAL_ID") in f
    assert ("ravi@gmail.com", "EMAIL") in f


def test_A10_phone():
    assert ("+91 98765 43210", "PHONE") in found("call +91 98765 43210")
    assert ("09876543210", "PHONE") in found("call 09876543210 now")


def test_A11_card_luhn():
    assert ("4539-1488-0343-6467", "FINANCIAL_ID") in found("card 4539-1488-0343-6467")
    assert not found("card 4539-1488-0343-6468", "FINANCIAL_ID")


def test_A12_no_aadhaar_inside_longer_digit_run():
    assert not found(f"ref 9{AADHAAR}45", "GOV_ID")
    card = f"4111 {fmt(AADHAAR)}"  # last 12 digits of a spaced card are a valid Aadhaar by construction
    assert not found(f"Card: {card} ok", "GOV_ID")
    assert (fmt(AADHAAR), "GOV_ID") in found(f"Aadhaar {fmt(AADHAAR)}, phone next")


# ---------- B. Developer secrets ----------
# built by concatenation so these synthetic test fixtures (fake, never real) don't sit
# in source as literal secret-shaped strings that trip automated secret scanners
SECRETS = ["AKIA" + "Z7QW2E5R8T1Y3U6I", "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8", "sk_live_" + "4eC39HqLyjWDarjtT1zdp7dc",
           "xoxb-" + "123456789012-abcdefghij", "AIza" + "SyD3x9Lq2Vb7Nc4Mz8Kp1Rt6Yw0Ue5Io3As",
           "eyJhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxMjM0In0." + "dBjftJeZ4CVPmB92K27uhbUJU1p1rwW1gFWFOEjXk"]


def test_B1_B3_known_prefixes_and_jwt():
    for s in SECRETS:
        assert (s, "API_SECRET") in found(f"key: {s}\n"), s


def test_B2_pem_block():
    pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEAx7\nAbCdEf==\n-----END RSA PRIVATE KEY-----"
    assert (pem, "API_SECRET") in found(f"x\n{pem}\ny")


def test_B4_db_uri():
    f = found("DATABASE_URL=postgres://admin:S3cr3t!@10.0.0.5/orders")
    assert ("S3cr3t!", "CREDENTIAL") in f and ("10.0.0.5", "INTERNAL_NET") in f
    assert not any(v.startswith("postgres") for v, _ in f)


def test_B5_assignments_mask_value_keep_key():
    r = protect('password = "Kaveri#9921!"\nAPI_KEY=q8Zr2LmT0vX5pW')
    assert "password = \"«CREDENTIAL_1»\"" in r.masked and "API_KEY=«API_SECRET_1»" in r.masked


def test_B5b_prefixed_env_keys():
    text = "DB_PASS=Falcon#3472%\nMYSQL_ROOT_PASSWORD: t0pS3cret!\nGH_TOKEN=abc123XYZ789\ncompass=north"
    f = found(text)
    assert ("Falcon#3472%", "CREDENTIAL") in f and ("t0pS3cret!", "CREDENTIAL") in f
    assert ("abc123XYZ789", "API_SECRET") in f and not any(v == "north" for v, _ in f)


def test_B6_dummies_untouched():
    text = ("API_KEY=YOUR_API_KEY_HERE\nSTRIPE=sk_test_EXAMPLE\npassword=${DB_PASS}\n"
            "db_pass = process.env.DB_PASS\ntoken: <token>\npassword: changeme\nsecret=xxxxxxxx\n"
            "AWS=AKIAIOSFODNN7EXAMPLE\npwd=********")
    assert protect(text).spans == []


def test_B7_real_looking_sk_test_masked():
    assert ("sk_test_51HqLyjWDarjtT1zdp7dc", "API_SECRET") in found("k=sk_test_51HqLyjWDarjtT1zdp7dc")


def test_B10_B11_ips():
    f = found("hit 10.24.18.9. then 172.20.1.1, 192.168.1.10; local 127.0.0.1 0.0.0.0 dns 8.8.8.8")
    assert {v for v, _ in f} == {"10.24.18.9", "172.20.1.1", "192.168.1.10"}


def test_B12_dummy_email_domains():
    assert not found("mail user@example.com or test@test.com or git@github.com", "EMAIL")


# ---------- D. Align and merge ----------
def test_D1_hallucinated_span_dropped():
    r = protect("Meeting at noon.", model=FakeModel({}) )
    assert r.spans == []
    r = protect("Meeting at noon.", model=lambda c: [{"text": "Zubair Khan", "type": "PERSON"}])
    assert r.spans == [] and r.report["unverified_model_spans"] == 1


def test_D2_whitespace_normalised_model_span():
    text = f"order {fmt(BAD)} pending"
    r = protect(text, model=lambda c: [{"text": BAD, "type": "GOV_ID"}])
    assert fmt(BAD) in {text[s.start:s.end] for s in r.spans}


def test_D3_D4_case_and_all_occurrences():
    text = "Ananya called. ANANYA again. ananya third."
    r = protect(text, model=FakeModel({"Ananya": "PERSON"}))
    assert len(r.spans) == 3 and len(set(r.placeholders)) == 1


def test_D5_word_boundary():
    assert locate("program Ramesh Ram.", "Ram") == [(15, 18)]


def test_D6_nested_longest_wins():
    text = "write to ananya.rao@kaveri.in"
    r = protect(text, model=FakeModel({"ananya.rao": "PERSON"}))
    assert [(text[s.start:s.end], s.type) for s in r.spans] == [("ananya.rao@kaveri.in", "EMAIL")]


def test_D7_tie_prefers_critical_then_regex():
    a, b = Span(0, 10, "PERSON", "model"), Span(0, 10, "GOV_ID", "regex")
    assert merge([a, b]) == [b]


def test_D8_span_across_chunk_boundary():
    filler = "log line ok\n" * 249  # 2988 chars, so the name straddles the 3000-char chunk edge
    text = filler + "Vikram Sethupathi joined\n" + "tail\n" * 50
    m = FakeModel({"Vikram Sethupathi": "PERSON"})
    r = protect(text, model=m)
    assert m.calls >= 2 and "Vikram" not in r.masked


def test_D9_unicode_offsets():
    text = "नमस्ते 🙏 call 98765 43210 ठीक"
    r = protect(text)
    assert "«PHONE_1»" in r.masked and r.masked.startswith("नमस्ते 🙏 call ")


def test_D10_crlf_preserved():
    text = "a\r\nphone 98765 43210\r\nb\r\n"
    v = Vault()
    r = protect(text, vault=v)
    assert r.masked.count("\r\n") == 3 and v.restore(r.masked).text == text


def test_D11_short_spans_dropped():
    assert locate("A B C", "A") == []


def test_D12_policy_before_merge():
    text = "Contract with Ananya Rao Consultants signed"
    r = protect(text, "BALANCED", FakeModel({"Ananya Rao Consultants": "ORG_PRIVATE", "Ananya Rao": "PERSON"}))
    assert [(text[s.start:s.end], s.type) for s in r.spans] == [("Ananya Rao", "PERSON")]


# ---------- E. Vault and restore ----------
def test_E1_round_trip_exact():
    text = (f"Aadhaar {fmt(AADHAAR)}, PAN ABCPE1234F, ravi@gmail.com\n"
            "postgres://admin:S3cr3t!@10.0.0.5/db and again ravi@gmail.com")
    v = Vault()
    r = protect(text, vault=v)
    assert len(r.spans) >= 5 and v.restore(r.masked).text == text


def test_E2_first_name_links_to_full_name():
    v = Vault()
    r = protect("Ananya Rao signed. Later Ananya called.", model=FakeModel({"Ananya Rao": "PERSON", "Ananya": "PERSON"}), vault=v)
    assert r.masked == "«PERSON_1» signed. Later «PERSON_1» called."
    assert v.restore("Reply to «PERSON_1».").text == "Reply to Ananya Rao."  # canonical = longest form


def test_E3_ambiguous_first_name():
    m = FakeModel({"Ananya Rao": "PERSON", "Ananya Iyer": "PERSON"})
    v = Vault()
    protect("Ananya Rao and Ananya Iyer met.", model=m, vault=v)
    r = protect("Then Ananya left.", model=FakeModel({"Ananya": "PERSON"}), vault=v)
    assert r.masked == "Then «PERSON_3» left." and r.report["ambiguous"] == ["PERSON"]


def test_E4_preexisting_placeholder_text():
    v = Vault()
    text = "Template uses «PERSON_1». Real: Ravi Kumar."
    r = protect(text, model=FakeModel({"Ravi Kumar": "PERSON"}), vault=v)
    assert "«PERSON_2»" in r.masked and "«PERSON_1»" in r.masked
    out = v.restore(r.masked)
    assert out.text == text and out.unknown_tokens == []


def test_E5_fuzzy_restore_forms():
    v = Vault()
    protect("Ananya Rao", model=FakeModel({"Ananya Rao": "PERSON"}), vault=v)
    for form in ["«PERSON_1»", "PERSON_1", "[PERSON_1]", "[Person 1]", "<person_1>", "«person_1»", "{PERSON-1}"]:
        assert v.restore(f"Hi {form}!").text == "Hi Ananya Rao!", form
    assert v.restore("Person 1 and Person 2 are roles").text == "Person 1 and Person 2 are roles"


def test_E5b_multiword_type_restore():
    v = Vault()
    fake_key = "AKIA" + "Z7QW2E5R8T1Y3U6I"  # synthetic, concatenated to avoid tripping secret scanners
    protect(f"key {fake_key}", vault=v)
    assert v.restore("use [API SECRET 1] here").text == f"use {fake_key} here"


def test_E6_E7_unknown_and_missing_tokens():
    v = Vault()
    protect("call 98765 43210 or mail ravi@gmail.com", vault=v)
    out = v.restore("I called «PHONE_1» and «PERSON_9».")
    assert out.unknown_tokens == ["«PERSON_9»"] and out.missing_tokens == ["«EMAIL_1»"]


def test_E8_possessive():
    v = Vault()
    protect("Ananya Rao", model=FakeModel({"Ananya Rao": "PERSON"}), vault=v)
    assert v.restore("«PERSON_1»'s file").text == "Ananya Rao's file"


def test_E9_ttl_expiry():
    t = [0.0]
    v = Vault(ttl_seconds=1800, clock=lambda: t[0])
    protect("call 98765 43210", vault=v)
    t[0] = 1801
    try:
        v.restore("«PHONE_1»")
        assert False, "should expire"
    except VaultExpired:
        pass
    t[0] = 1802  # vault was reset at 1801; it is usable again but empty
    assert v.restore("«PHONE_1»").restored == 0


def test_E10_shred():
    v = Vault()
    protect("call 98765 43210", vault=v)
    v.shred()
    assert v.restore("«PHONE_1»").restored == 0


def test_E11_shared_registry_across_calls():
    v = Vault()
    a = protect("mail ravi@gmail.com", vault=v)
    b = protect("again ravi@gmail.com and sita@gmail.com", vault=v)
    assert "«EMAIL_1»" in a.masked and b.masked == "again «EMAIL_1» and «EMAIL_2»"


def test_E12_empty_input():
    for t in ("", "   \n"):
        r = protect(t, model=FakeModel({}))
        assert r.masked == t and r.spans == []


# ---------- F. Policy ----------
def test_F1_F2_F3_modes():
    text = "Kaveri Logistics paid ₹2.4L. key=YOUR_API_KEY_HERE"
    m = FakeModel({"Kaveri Logistics": "ORG_PRIVATE", "₹2.4L": "FINANCIAL_AMT"})
    assert protect(text, "DEVELOPER", m).spans == []
    strict = protect(text, "STRICT", m)
    assert len(strict.spans) == 2 and "YOUR_API_KEY_HERE" in strict.masked


def test_bad_mode_rejected():
    try:
        protect("x", "LOOSE")
        assert False
    except ValueError:
        pass


# ---------- G. Runtime safety ----------
def test_G1_no_model_warns_and_still_masks():
    r = protect("PAN ABCPE1234F")
    assert r.masked == "PAN «GOV_ID_1»" and "regex-only" in r.report["warnings"][0]


def test_G2_model_failure_keeps_regex():
    def broken(chunk):
        raise ValueError("bad json")
    r = protect("PAN ABCPE1234F", model=broken)
    assert r.masked == "PAN «GOV_ID_1»" and "model failed" in r.report["warnings"][0]
    try:
        parse_output("not json")
        assert False
    except ValueError:
        pass
    assert parse_output('{"spans":[{"text":"a b","type":"PERSON"},{"text":"x","type":"BOGUS"}]}') == \
        [{"text": "a b", "type": "PERSON"}]


def test_G6_model_server_must_be_local():
    for bad in ("http://10.0.0.5:8080", "http://localhost.evil.com", "https://api.example.com"):
        try:
            LlamaServerModel(bad)
            assert False, bad
        except ValueError:
            pass
    LlamaServerModel("http://127.0.0.1:8080")


def test_G7_report_has_no_raw_values():
    r = protect("PAN ABCPE1234F mail ravi@gmail.com", model=FakeModel({"Ravi": "PERSON"}))
    dumped = json.dumps(r.report)
    assert "ABCPE1234F" not in dumped and "ravi" not in dumped.lower()


# ---------- tooling ----------
def test_chunker_covers_text():
    text = "".join(f"line {i}\n" for i in range(2000))
    chunks = chunk_text(text)
    assert chunks[0][0] == 0 and chunks[-1][0] + len(chunks[-1][1]) == len(text)
    assert all(text[o:o + len(c)] == c for o, c in chunks)
    assert all(chunks[i + 1][0] < chunks[i][0] + len(chunks[i][1]) for i in range(len(chunks) - 1))  # overlap


def test_metrics():
    text = "PAN ABCPE1234F and Ravi"
    gold = [{"text": "ABCPE1234F", "type": "GOV_ID"}, {"text": "Ravi", "type": "PERSON"}]
    pred = protect(text).spans  # regex finds PAN, misses Ravi
    m = evaluate([{"text": text, "gold": gold, "pred": pred},
                  {"text": "clean", "gold": [], "pred": []}])
    assert m["critical_leak_rate"] == 0.0 and m["clean_fp_rate"] == 0.0
    assert m["per_type"]["PERSON"]["r"] == 0.0 and m["per_type"]["GOV_ID"]["f1"] == 1.0


def test_audit_gate():
    text = "PAN ABCPE1234F belongs to Ravi Kumar"
    good = {"text": text, "spans": [{"text": "Ravi Kumar", "type": "PERSON"}]}
    assert check_row(good, set(), set()) is None
    assert check_row({**good, "spans": [{"text": "Zubair", "type": "PERSON"}]}, set(), set()) == "span_not_in_text"
    assert check_row({**good, "spans": [{"text": "Ravi", "type": "NAME"}]}, set(), set()) == "bad_type"
    assert check_row(good, set(), {"ABCPE1234F"}) == "test_leakage"


def test_filter_drops_only_certain_non_private():
    # dropped: variable names, loopback, hashes/UUIDs, placeholders, wrong-shape values
    for v, t in [("GITHUB_TOKEN", "API_SECRET"), ("localhost:5432", "INTERNAL_NET"), ("127.0.0.1", "INTERNAL_NET"), ("127.0.0.1:9090/metrics", "INTERNAL_NET"), ("your local .env", "INTERNAL_NET"),
                 ("9f86d081884c7d659a2feaa0c55ad015", "FINANCIAL_AMT"), ("YOUR_API_KEY_HERE", "API_SECRET"),
                 ("3fa85f64-5717-4562-b3fc-2c963f66afa6", "USERNAME")]:
        assert not keep_model_span(v, t), (v, t)
    # kept: real values, incl. all-digit IDs that look hex-ish and a hex string the model calls a secret
    for v, t in [("2345 6789 0124", "GOV_ID"), ("234567890124", "GOV_ID"), ("98765 43210", "PHONE"),
                 ("ghp_" + "a1B2" * 9, "API_SECRET"), ("9f86d081884c7d659a2feaa0c55ad015", "API_SECRET"), ("9f86d081884c7d659a2feaa0c55ad015", "FINANCIAL_ID"),
                 ("10.24.18.9", "INTERNAL_NET"), ("db prod 10.0.0.5", "INTERNAL_NET"), ("Ananya Rao", "PERSON"), ("Guntur", "ADDRESS"), ("68519358445", "FINANCIAL_AMT"), ("Ravi", "EMAIL"),
                 ("₹12,40,000", "FINANCIAL_AMT"), ("the only woman engineer in the Pune plant", "INDIRECT_PII")]:
        assert keep_model_span(v, t), (v, t)


def test_model_gets_no_hints_and_filter_applies():
    seen = []
    def model(chunk):
        seen.append(chunk)
        return [{"text": "GITHUB_TOKEN", "type": "API_SECRET"}, {"text": "Ravi Kumar", "type": "PERSON"}]
    r = protect("Set GITHUB_TOKEN for Ravi Kumar, PAN ABCPE1234F", model=model)
    assert "PRE_DETECTED" not in build_prompt("x")
    assert [s.type for s in r.spans] == ["PERSON", "GOV_ID"] and r.report["filtered_model_spans"] == 1


def test_sandbox_numbers_are_dummies():
    from zeroleak.scanner import is_dummy
    for v in ["4242 4242 4242 4242", "4111-1111-1111-1111", "5555555555554444"]:
        assert is_dummy(v) and not scan(f"card {v}"), v
    assert not is_dummy("4539 1488 0343 6467") and not is_dummy("2345 6789 0124")


def test_private_suffix_hosts():
    assert ("db-prod-03.palardx.internal", "INTERNAL_NET") in found("GET https://db-prod-03.palardx.internal/api")
    assert ("printer.local", "INTERNAL_NET") in found("ping printer.local.")
    for t in ["app.local.dev staging", "see docs.internal-tools.com", "edit /etc/hosts locally"]:
        assert not found(t, "INTERNAL_NET"), t


def test_name_followup_masks_bare_first_and_last_name():
    model = lambda c: [{"text": "Farah Gill", "type": "PERSON"}]
    r = protect("Farah Gill joined in May. Later Farah led the audit; Gill signed it. Farahnaz did not.", model=model)
    assert "Farah" not in r.masked.replace("Farahnaz", "") and "Gill" not in r.masked, r.masked
    assert "Farahnaz" in r.masked and len(set(r.placeholders)) == 1  # same person, one placeholder
    # no follow-up without a multi-word name; lowercase words never match
    r = protect("Rose Mary sent the rose report. Rosewood Ltd too.",
                model=lambda c: [{"text": "Rose Mary", "type": "PERSON"}])
    assert "rose report" in r.masked and "Rosewood" in r.masked, r.masked


def test_chat_speaker_names():
    chat = ("[7:02 PM] Nandini Hegde: send me the file\n"
            "12/03/24, 19:05 - Ravi K: ok\n"
            "[12.03.24 19:06] You: done\n"
            "Note: this line has no timestamp\n"
            "10:15 Error: disk full\n12:01:33 INFO: started\n9:30 Standup: sprint review\n09:30 - Planning: Q1")
    got = {(chat[s.start:s.end]) for s in scan(chat) if s.type == "PERSON"}
    assert {"Nandini Hegde", "Ravi K"} <= got and not got & {"You", "Note", "Error", "INFO", "Standup", "Planning"}
    r = protect(chat.splitlines()[0] + "\nNandini will call later", model=None)
    assert "Nandini" not in r.masked, r.masked  # speaker rule + follow-up works regex-only too


def test_spaced_pan_relabelled_as_gov_id():
    model = lambda c: [{"text": "J W X C J 1 9 4 0 C", "type": "FINANCIAL_ID"}]
    r = protect("PAN is J W X C J 1 9 4 0 C ok", model=model)
    assert [s.type for s in r.spans] == ["GOV_ID"]
    r = protect("acct 50100234567812", model=lambda c: [{"text": "50100234567812", "type": "FINANCIAL_ID"}])
    assert [s.type for s in r.spans] == ["FINANCIAL_ID"]


def test_spaced_pan_regex_needs_context_and_more_chat_formats():
    assert ("WCPCG 4956 J", "GOV_ID") in found("pan no WCPCG 4956 J / acc 123")
    assert ("J W X C J 1 9 4 0 C", "GOV_ID") in found("PAN: J W X C J 1 9 4 0 C")
    assert not found("order HELLO 2024 A shipped", "GOV_ID")  # no PAN context
    chat = "[3:05 PM] Tarun Dutta\nCan someone review?\nFarah Gill  11:22 AM\nshared it"
    got = {chat[s.start:s.end] for s in scan(chat) if s.type == "PERSON"}
    assert got == {"Tarun Dutta", "Farah Gill"}, got


def test_surname_extension_and_bare_time_filter():
    r = protect("Reference for Nandini Dutta: Nandini was punctual.",
                model=lambda c: [{"text": "Nandini", "type": "PERSON"}])
    assert "Dutta" not in r.masked and len(set(r.placeholders)) == 1, r.masked
    for v in ["11:20 AM", "12/09/26, 8:15 pm", "[10.12.26 21:40]".strip("[]"), "March", "Friday"]:
        assert not keep_model_span(v, "PRIVATE_DATE"), v
    for v in ["3 Nov 1991", "12/03/1991", "March 4"]:
        assert keep_model_span(v, "PRIVATE_DATE"), v


def test_secret_span_extends_to_token_and_curl_user():
    t = "curl -u venkat_860:Falcon$8833? https://x.internal/api"
    assert ("Falcon$8833?", "CREDENTIAL") in found(t)  # regex alone
    r = protect("login with Falcon$8833? then", model=lambda c: [{"text": "Falcon$8833", "type": "CREDENTIAL"}])
    assert "?" not in r.masked and r.masked.endswith(" then"), r.masked
    r = protect('pwd="Kaveri#9921!", ok', model=lambda c: [{"text": "Kaveri#9921", "type": "CREDENTIAL"}])
    assert '"' in r.masked and ", ok" in r.masked, r.masked  # stops at quote/comma


def test_spaced_pan_label():
    assert ("Q W E P T 1 2 3 4 Z", "GOV_ID") in found("P A N : Q W E P T 1 2 3 4 Z | call later")
    assert ("QWEPT 1234 Z", "GOV_ID") in found("p.a.n. QWEPT 1234 Z")
    for t in ["company QWEPT 1234 Z", "span QWEPT 1234 Z", "japan QWEPT 1234 Z"]:
        assert not found(t, "GOV_ID"), t


def test_db_uri_password_containing_at_sign():
    # found via data/handwritten: redis://cache:RedisP@ss2026@10.0.8.21:6379/0 was truncated to "RedisP"
    assert ("RedisP@ss2026", "CREDENTIAL") in found("redis://cache:RedisP@ss2026@10.0.8.21:6379/0")
    assert ("S3cureP@ss99", "CREDENTIAL") in found("postgres://app_user:S3cureP@ss99@db.internal.corp:5432/orders")
    assert ("S3cr3t!", "CREDENTIAL") in found("postgres://admin:S3cr3t!@10.0.0.5/db")  # no '@' in password: unaffected


def test_webhook_signing_secret():
    assert ("whsec_8a9b7c6d5e4f3a2b1c0d9e8f7a6b5c4d", "API_SECRET") in found(
        "key=whsec_8a9b7c6d5e4f3a2b1c0d9e8f7a6b5c4d customer=x@example.com")


def test_written_date_shape_not_overclaimed_by_regex():
    # a written-date regex was tried and reverted: the shape is identical in clean news prose
    # and in a private date, with no reliable context signal found. Must stay model-only, unmasked here.
    assert not found("signed the deal in Brussels on December 16, 2026", "PRIVATE_DATE")
    assert not found("Release v3.12.0 (2026-11-30) drops Python 3.9 support", "PRIVATE_DATE")
    assert not found("12/03/24, 19:05 - Ravi K: ok", "PRIVATE_DATE")


def test_gov_id_demoted_when_shape_does_not_match():
    for text, val in [
        ("account owner smishra_fin was unlocked", "smishra_fin"),
        ("lab report for MRN-458921: creatinine 1.4", "MRN-458921"),
        ("reachable at 98492 31045 for a callback", "98492 31045"),
    ]:
        r = protect(text, model=lambda c: [{"text": val, "type": "GOV_ID"}])
        assert [s.type for s in r.spans] == ["FINANCIAL_ID"], (text, r.spans)
    # real GOV_ID shapes must still come through as GOV_ID, model or regex
    r = protect("PAN ABCPE1234F on file", model=lambda c: [{"text": "ABCPE1234F", "type": "GOV_ID"}])
    assert [s.type for s in r.spans] == ["GOV_ID"]
    r = protect(f"id {fmt(BAD)} ok", model=lambda c: [{"text": fmt(BAD), "type": "GOV_ID"}])
    assert [s.type for s in r.spans] == ["GOV_ID"]
    # OCR-damaged Aadhaar (0->O, 1->l): must stay GOV_ID, not get demoted
    ocr_aadhaar = "2367944726O2"
    r = protect(f"Aadhar no {ocr_aadhaar}", model=lambda c: [{"text": ocr_aadhaar, "type": "GOV_ID"}])
    assert [s.type for s in r.spans] == ["GOV_ID"]


def test_model_mislabeled_email_relabeled_to_email():
    # Compact IQ3_M may label an email as FINANCIAL_ID; _relabel must restore EMAIL without touching UPI IDs.
    r = protect("Apply Here: priya@demo.in", mode="BALANCED",
                model=lambda c: [{"text": "priya@demo.in", "type": "FINANCIAL_ID"}])
    assert r.masked == "Apply Here: «EMAIL_1»"
    assert [s.type for s in r.spans] == ["EMAIL"]
    # UPI IDs have no dot-TLD and must stay FINANCIAL_ID
    r_upi = protect("Pay suresh82@ybl now", mode="BALANCED",
                    model=lambda c: [{"text": "suresh82@ybl", "type": "FINANCIAL_ID"}])
    assert [s.type for s in r_upi.spans] == ["FINANCIAL_ID"]


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok  ", name)
            except Exception as e:
                failed += 1
                print("FAIL", name, repr(e))
    sys.exit(1 if failed else 0)
