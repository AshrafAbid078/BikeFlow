import json
import sys
from hashlib import sha256

from ml import data
from scripts import prepare_data


def test_local_override_uses_no_network(monkeypatch, tmp_path):
    source = tmp_path / "source.csv"
    payload = (
        ",".join(data.COLUMNS) + "\n1,2011-01-01,1,0,1,0,0,6,0,1,0.2,0.3,0.5,0.1,0,4,4\n"
    ).encode("utf-8")
    source.write_bytes(payload)
    monkeypatch.setattr(data, "HOUR_CSV_SHA256", sha256(payload).hexdigest())

    def unexpected_download():
        raise AssertionError("local mode must not fetch the UCI archive")

    monkeypatch.setattr(prepare_data, "download_hour_csv", unexpected_download)
    output = tmp_path / "data" / "hour.csv"
    report = tmp_path / "reports" / "audit.json"
    monkeypatch.setattr(sys, "argv", [
        "prepare_data", "--local-file", str(source), "--output", str(output), "--report", str(report),
    ])

    assert prepare_data.main() == 0
    assert output.read_bytes() == payload
    assert json.loads(report.read_text(encoding="utf-8"))["observed_rows"] == 1


def test_rejected_input_does_not_replace_existing_output(monkeypatch, tmp_path, capsys):
    source = tmp_path / "source.csv"
    source.write_bytes(b"corrupt")
    output = tmp_path / "hour.csv"
    output.write_bytes(b"existing")
    report = tmp_path / "audit.json"
    report.write_text("existing", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [
        "prepare_data", "--local-file", str(source), "--output", str(output), "--report", str(report),
    ])

    assert prepare_data.main() == 1
    assert "SHA-256 mismatch" in capsys.readouterr().err
    assert output.read_bytes() == b"existing"
    assert report.read_text(encoding="utf-8") == "existing"
