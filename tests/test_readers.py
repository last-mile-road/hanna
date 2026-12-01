"""The table reader must never claim a block it cannot read.

The owner's rule: hand/feet and skin patches are visual annotation and stay with the
9B. This pins both halves of that — the routing file, and the reader's own refusal —
so a later edit to routing cannot quietly send a diagram to MinerU.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from core import readers, settings
from core.forms import load_form_pack

COUNTRY = settings.COUNTRIES_DIR / "mozambique"
VISUAL_BLOCKS = {"hand_feet_assessment", "skin_patch", "visit1_sensory", "visit2_sensory",
                 "visit3_sensory", "visit4_sensory"}
TABLE_BLOCKS = {
    "def_exam", "nerve_assessment", "prednisolone",
    "visit1_nerve", "visit2_nerve", "visit3_nerve", "visit4_nerve",
    "visit1_def_exam", "visit2_def_exam", "visit3_def_exam", "visit4_def_exam",
}


def test_routing_sends_only_tables_to_mineru():
    routing = yaml.safe_load((COUNTRY / "routing.yaml").read_text())
    mineru_blocks = {b for b, p in routing["blocks"].items() if p == "mineru-standard"}
    assert mineru_blocks == TABLE_BLOCKS
    assert not (mineru_blocks & VISUAL_BLOCKS)


def test_reader_refuses_visual_blocks(tmp_path: Path):
    crop = tmp_path / "crop.jpg"
    crop.write_bytes(b"not read: the block check runs before any request")
    for block in ("hand_feet_assessment", "skin_patch", "general_demographic"):
        with pytest.raises(ValueError, match="no table reader"):
            readers.read_block(crop, block)


def test_supported_blocks_match_the_routing():
    assert readers.SUPPORTED_BLOCKS == TABLE_BLOCKS


def test_box_routing_covers_both_sides_and_sends_every_table_to_mineru():
    """The test route runs both pages on the box; a new back table must not fall
    silently to the VLM, and a new block must not name a missing profile."""
    routing = yaml.safe_load((COUNTRY / "routing-box.yaml").read_text())
    assert routing["default"] == "box-qwen35-9b-v1"
    assert routing["fallback"] == "box-qwen35-9b-v1"
    mineru_blocks = {b for b, p in routing["blocks"].items() if p == "mineru-standard"}
    assert mineru_blocks == TABLE_BLOCKS
    allowed = {"box-qwen35-9b-v1", "mineru-standard"}
    for form_file in ("form.draft.yaml", "form.back.yaml"):
        for block in load_form_pack("mozambique", form_file).blocks:
            assert routing["blocks"].get(block.id, routing["default"]) in allowed, block.id
            if block.block_type == "annotated_table":
                assert routing["blocks"].get(block.id) == "mineru-standard", block.id


def test_warm_box_returns_when_ready(monkeypatch):
    seen = []

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps(self.payload).encode()

    def fake_urlopen(request, timeout=0):
        seen.append(request.full_url)
        return Response({"ready": request.full_url.endswith("/ready")})

    monkeypatch.setattr(readers.urllib.request, "urlopen", fake_urlopen)
    assert readers.warm_box("https://box/llm/v1", "key", timeout=5) is True
    assert seen[0].endswith("/warm")
    assert seen[-1].endswith("/ready")
    assert "llm" not in seen[0]


def test_warm_box_can_wait_for_one_engine(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps(
                {"ready": False,
                 "engines": {"mineru": {"ready": True}, "llm": {"ready": False}}}
            ).encode()

    monkeypatch.setattr(
        readers.urllib.request, "urlopen", lambda request, timeout=0: Response()
    )
    assert readers.warm_box("https://box/parse/mineru", "key", timeout=5,
                            engine="mineru") is True
    assert readers.warm_box("https://box/llm/v1", "key", timeout=0,
                            engine="llm") is False


def test_warm_box_gives_up_after_the_timeout(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b'{"ready": false}'

    monkeypatch.setattr(
        readers.urllib.request, "urlopen", lambda request, timeout=0: Response()
    )
    assert readers.warm_box("https://box/parse/mineru", "key", timeout=0) is False


def test_treatment_is_routed_to_the_model_not_the_reader():
    """MinerU sees the grid's structure at advanced but not its handwriting."""
    routing = yaml.safe_load((COUNTRY / "routing.yaml").read_text())
    assert routing["blocks"]["treatment_follow"] == "or-qwen3vl-8b-v1"
    with pytest.raises(ValueError, match="no table reader"):
        readers.read_block(Path("/dev/null"), "treatment_follow")


def test_treatment_grid_maps_months_to_doses_and_misses():
    """The real form16 advanced-tier shape: two printed rows per year, `20.25` for 2025."""
    months = "".join(f"<td>{name}</td>" for name in
                     ("Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
                      "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"))
    blanks = "<td></td>"
    markdown = (
        "<table>"
        '<tr><td rowspan="2">ANO</td><td rowspan="2"></td>'
        '<td colspan="12">Doses mensais supervisados</td><td rowspan="2">dosesmeses</td></tr>'
        f"<tr>{months}</tr>"
        '<tr><td rowspan="2">20.25</td><td>Dia</td>'
        f"{blanks * 4}<td>31/5Sa2</td>{blanks * 7}</tr>"
        f'<tr><td>Rubrica/Faltou</td>{blanks * 12}</tr>'
        "</table>"
    )
    values = readers.READERS["treatment_follow"](markdown)
    grid = yaml.safe_load(values["treatment_grid"])
    row = grid["rows"][0]
    assert row["year"] == 2025
    assert row["doses"] == [{"month": 5, "day": 31}]
    assert row["missed_months"] == []


def test_back_reader_maps_front_pairs_to_visit_pairs():
    raw = {
        "right_eye_blinking": "+",
        "ehf_right_eye": "2",
        "right_hipothenar": "N",
    }
    assert readers._back_values(raw, 1, readers.BACK_DEF_MAP) == {
        "v1_eye_blinking_right": "+",
        "v1_disability_grade_eye_right": "2",
        "v1_finger_abduction_right": "N",
    }
    assert readers._back_values(
        {"nerve_enlargement_cubital_right": "+"}, 2, {}
    ) == {"v2_nerve_enlargement_cubital_right": "+"}

def _prednisolone_markdown(filled_weeks: int) -> str:
    lines = ["| data | semana | dose diário | responsável |", "| --- | --- | --- | --- |"]
    doses = [40, 40, 30, 30, 20, 20, 15, 15, 10, 10, 5, 5]
    for week in range(1, 13):
        date = "2026-01-05" if week <= filled_weeks else ""
        signature = "ok" if week <= filled_weeks else ""
        lines.append(f"| {date} | {week} | {doses[week - 1]} mg | {signature} |")
    return "\n".join(lines)


def test_prednisolone_is_headline_not_weekly_detail():
    blank = readers.READERS["prednisolone"](_prednisolone_markdown(0))
    assert blank == {}, "printed doses alone are not a started course"

    partial = readers.READERS["prednisolone"](_prednisolone_markdown(4))
    assert partial["prednisolone_status"] == "in_progress"
    assert partial["prednisolone_weeks_recorded"] == "4"

    complete = readers.READERS["prednisolone"](_prednisolone_markdown(12))
    assert complete["prednisolone_status"] == "completed"
    assert complete["prednisolone_weeks_recorded"] == "12"


def test_nerve_header_accepts_both_portuguese_spellings():
    rows = ("<table><tr><td></td><td colspan=\"2\">Nervocubital</td>"
            "<td colspan=\"2\">Radialcutâneo</td><td colspan=\"2\">{pop}</td></tr>"
            "<tr><td></td><td>D</td><td>E</td><td>D</td><td>E</td><td>D</td><td>E</td></tr>"
            "<tr><td>Grosso</td><td>-</td><td>+</td><td>-</td><td>-</td><td>+</td><td>-</td></tr>"
            "<tr><td>Dor</td><td>-</td><td>+</td><td>-</td><td>-</td><td>-</td><td>-</td></tr></table>")
    for spelling in ("Popliteoexterno", "Popilíteoexterno"):
        values = readers._nerve(rows.format(pop=spelling))
        assert len(values) == 12
        assert values["nerve_enlargement_popliteal_external_right"] == "+"


def test_demographic_mineru_text_maps_to_the_block_pairs():
    markdown = (
        '<table><tr><td>República de MoçambiqueMinistério de Saúde '
        '<img src="images/page_0_table_image_1_1.jpg"/>Programa Nacional de '
        'Controlo da Lepra</td><td>Número Individual do doente de Lepra (NIL):'
        'KDR-55-7210</td></tr><tr><td colspan="2">Nome completoSamuel Alberto '
        'JoãoAno de nascimento/Idade: 1972 Celular: 825432660: M √F □Distrito:'
        'Balama Localidade: ImpiriPessoa de Referência: Chefe da AlderaUnidade '
        'Sanitária/Aldeia: Impiri</td></tr></table>'
    )
    values = readers.parse_demographic_markdown(markdown)
    assert values["unique_nr"] == "KDR-55-7210"
    assert values["patient_name"] == "Samuel Alberto João"
    assert values["birth_year"] == "1972"
    assert values["cellphone_nr"] == "825432660"
    assert values["district"] == "Balama"
    assert values["locality"] == "Impiri"
    assert values["patient_reference"] == "Chefe da Aldera"
    assert values["village_name"] == "Impiri"


def test_read_block_uses_the_shared_markdown_transport(monkeypatch, tmp_path):
    """The benchmark and the pipeline must send the same request shape."""
    image = tmp_path / "crop.jpg"
    image.write_bytes(b"not a real image: the transport is mocked")
    markdown = (
        "<table><tr><td></td><td colspan=\"2\">Nervocubital</td>"
        "<td colspan=\"2\">Radialcutâneo</td><td colspan=\"2\">Poplíteoexterno</td></tr>"
        "<tr><td></td><td>D</td><td>E</td><td>D</td><td>E</td><td>D</td><td>E</td></tr>"
        "<tr><td>Grosso</td><td>-</td><td>+</td><td>-</td><td>-</td><td>+</td><td>-</td></tr>"
        "<tr><td>Dor</td><td>-</td><td>+</td><td>-</td><td>-</td><td>-</td><td>-</td></tr></table>"
    )
    seen = {}

    def fake_post(url, path, key):
        seen["url"] = url
        return {"markdown": markdown}

    monkeypatch.setattr(readers.settings, "MINERU_URL", "https://box/parse/mineru")
    monkeypatch.setattr(readers.settings, "MINERU_KEY", "key")
    monkeypatch.setattr(readers.settings, "MINERU_LOCAL_BASE", "")
    monkeypatch.setattr(readers, "_post_file", fake_post)

    reading = readers.read_block(image, "nerve_assessment")

    assert "tier=standard" in seen["url"]
    assert reading.text != "{}"
    assert "nerve_enlargement_cubital_left" in reading.text
