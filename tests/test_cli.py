"""Test per cli.py con typer CliRunner."""
import json
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from dcat_ap_it_generator.cli import app

runner = CliRunner()

FIXTURES = Path(__file__).parent / "fixtures"
BASE_URL = "https://dati.trentino.it"

_CONFIG = {
    "portal": {"url": BASE_URL, "rows_per_page": 100},
    "catalog": {
        "uri": f"{BASE_URL}/catalog",
        "title": "Test",
        "publisher_name": "Ente",
        "language": "ITA",
    },
    "output": {"path": "output/catalog.ttl"},
}


def _write_config(tmp_path: Path, cfg: dict | None = None) -> Path:
    config_path = tmp_path / "config.yml"
    import yaml
    config_path.write_text(yaml.dump(cfg or _CONFIG))
    return config_path


# --- generate: dry-run ---

@patch("dcat_ap_it_generator.ckan_client.check_portal", return_value=(True, "CKAN 2.10"))
@patch("dcat_ap_it_generator.ckan_client.count_datasets", return_value=1)
@patch("dcat_ap_it_generator.ckan_client.fetch_all_datasets")
def test_generate_dry_run(mock_fetch, mock_count, mock_check, tmp_path):
    with open(FIXTURES / "dataset_minimal.json") as f:
        ds = json.load(f)
    mock_fetch.return_value = iter([ds])

    config_path = _write_config(tmp_path)
    result = runner.invoke(app, ["generate", "--config", str(config_path), "--dry-run"])
    # dry-run esce con codice 0
    assert result.exit_code == 0


# --- generate: config mancante ---

def test_generate_missing_config(tmp_path):
    result = runner.invoke(app, ["generate", "--config", str(tmp_path / "nope.yml")])
    assert result.exit_code == 1


# --- generate: config senza portal.url ---

def test_generate_invalid_config(tmp_path):
    config_path = _write_config(tmp_path, {"portal": {}, "catalog": {"uri": "x"}})
    result = runner.invoke(app, ["generate", "--config", str(config_path)])
    assert result.exit_code == 1


# --- generate: portale non raggiungibile ---

@patch("dcat_ap_it_generator.ckan_client.check_portal", return_value=(False, "refused"))
def test_generate_portal_unreachable(mock_check, tmp_path):
    config_path = _write_config(tmp_path)
    result = runner.invoke(app, ["generate", "--config", str(config_path)])
    assert result.exit_code == 1


# --- generate: --multi-catalog ---

@patch("dcat_ap_it_generator.ckan_client.check_portal", return_value=(True, "CKAN 2.10"))
@patch("dcat_ap_it_generator.ckan_client.count_datasets", return_value=2)
@patch("dcat_ap_it_generator.ckan_client.fetch_all_organizations")
@patch("dcat_ap_it_generator.ckan_client.fetch_all_datasets")
def test_generate_multi_catalog(mock_fetch, mock_orgs, mock_count, mock_check, tmp_path):
    ds1 = {
        "id": "ds-a", "title": "DS A", "metadata_created": "2024-01-01",
        "organization": {"id": "o1", "name": "atm", "title": "ATM"},
        "resources": [],
    }
    ds2 = {
        "id": "ds-b", "title": "DS B", "metadata_created": "2024-01-01",
        "organization": {"id": "o2", "name": "camcom", "title": "CamCom"},
        "resources": [],
    }
    mock_fetch.return_value = iter([ds1, ds2])
    mock_orgs.return_value = {
        "atm": {"name": "atm", "title": "ATM", "url": "https://atm.example/"},
        "camcom": {"name": "camcom", "title": "CamCom", "url": "https://camcom.example/"},
    }

    output = tmp_path / "out.ttl"
    config_path = _write_config(tmp_path)
    result = runner.invoke(
        app,
        ["generate", "--config", str(config_path), "--output", str(output), "--multi-catalog"],
    )
    assert result.exit_code == 0, result.output
    assert output.exists()

    # Verifica struttura: aggregator + 2 sub-catalog + dct:hasPart
    from rdflib import Graph, URIRef

    from dcat_ap_it_generator.namespaces import DCATAPIT, DCT
    g = Graph(); g.parse(str(output), format="turtle")
    _catalogs = set(g.subjects(None, None))
    cat_nodes = set(g.subjects(predicate=None, object=DCATAPIT.Catalog))
    # rdflib pattern correction:
    from rdflib.namespace import RDF
    cat_nodes = set(g.subjects(RDF.type, DCATAPIT.Catalog))
    assert len(cat_nodes) == 3  # 1 aggregator + 2 sub
    aggregator = URIRef(f"{BASE_URL}/catalog")
    assert aggregator in cat_nodes
    parts = set(g.objects(aggregator, DCT.hasPart))
    assert len(parts) == 2


def test_generate_multi_catalog_conflicts_with_organizations(tmp_path):
    config_path = _write_config(tmp_path)
    result = runner.invoke(
        app,
        ["generate", "--config", str(config_path), "--multi-catalog", "--organizations", "x"],
    )
    assert result.exit_code == 1
    assert "mutuamente esclusivi" in result.output


# --- validate: file non trovato ---

def test_validate_missing_file(tmp_path):
    result = runner.invoke(app, ["validate", str(tmp_path / "nope.ttl")])
    assert result.exit_code == 1


# --- validate: file valido (catalogo vuoto) ---

def test_validate_valid_empty_catalog(tmp_path):
    from dcat_ap_it_generator.mapper import build_catalog
    g = build_catalog(_CONFIG, [], BASE_URL)
    ttl_path = tmp_path / "test.ttl"
    g.serialize(destination=str(ttl_path), format="turtle")

    result = runner.invoke(app, ["validate", str(ttl_path)])
    # Può avere violazioni (catalogo vuoto), ma non deve crashare
    assert result.exit_code in (0, 1)
    # Non deve mostrare traceback Python
    assert "Traceback" not in result.output


# --- validate: regola SPARQL rotta viene segnalata ---

def test_validate_broken_rule_logged(tmp_path):
    from dcat_ap_it_generator.mapper import build_catalog
    g = build_catalog(_CONFIG, [], BASE_URL)
    ttl_path = tmp_path / "test.ttl"
    g.serialize(destination=str(ttl_path), format="turtle")

    rules_dir = tmp_path / "rules"
    rules_dir.mkdir()
    (rules_dir / "broken.rq").write_text("THIS IS NOT VALID SPARQL")

    result = runner.invoke(app, ["validate", str(ttl_path), "--rules-dir", str(rules_dir)])
    assert result.exit_code == 0  # nessuna violazione trovata
    # La regola rotta deve essere segnalata in output (stderr catturato da CliRunner)
    assert "Skip broken" in result.output or "Regole saltate: 1" in result.output


# --- validate: regola SPARQL valida trova violazione ---

def test_validate_finds_violation(tmp_path):
    """Una regola SPARQL che cerca Catalog senza dct:description deve trovare violazione."""
    from dcat_ap_it_generator.mapper import build_catalog
    cfg_no_desc = {**_CONFIG, "catalog": {**_CONFIG["catalog"], "description": None}}
    g = build_catalog(cfg_no_desc, [], BASE_URL)
    ttl_path = tmp_path / "test.ttl"
    g.serialize(destination=str(ttl_path), format="turtle")

    rules_dir = tmp_path / "rules"
    rules_dir.mkdir()
    # Regola semplice: trova Catalog senza description
    (rules_dir / "test-rule.rq").write_text("""
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dct: <http://purl.org/dc/terms/>
SELECT ?Rule_ID ?Rule_Severity ?Class_Name ?Rule_Description ?Message WHERE {
    ?s a dcat:Catalog .
    FILTER NOT EXISTS { ?s dct:description ?d }
    BIND("test-rule" AS ?Rule_ID)
    BIND("warning" AS ?Rule_Severity)
    BIND("Catalog" AS ?Class_Name)
    BIND("Missing description" AS ?Rule_Description)
    BIND("Catalog without description" AS ?Message)
}
""")

    result = runner.invoke(app, ["validate", str(ttl_path), "--rules-dir", str(rules_dir)])
    assert result.exit_code == 0  # solo warning, non errori
    assert "1 warning" in result.output
    assert "Catalog without description" in result.output


# --- scrittura atomica del TTL (issue #3) ---

def test_serialize_atomic_leaves_previous_output_intact(tmp_path):
    """Se la serializzazione fallisce, l'output precedente non va toccato."""
    import pytest
    import typer

    from dcat_ap_it_generator.cli import _serialize_atomic

    output = tmp_path / "catalog.ttl"
    output.write_text("# catalogo valido precedente\n")

    class _Exploding:
        def serialize(self, destination, format):
            Path(destination).write_text("<a> <b> <c> .\n")  # scrittura parziale
            raise Exception("boom")  # noqa: TRY002 - test-only sentinel per fixture

    with pytest.raises(typer.Exit) as exc:
        _serialize_atomic(_Exploding(), output)

    assert exc.value.exit_code == 1
    assert output.read_text() == "# catalogo valido precedente\n"
    assert list(tmp_path.glob(".*tmp")) == [], "nessun file temporaneo residuo"


def test_serialize_atomic_writes_on_success(tmp_path):
    from dcat_ap_it_generator.cli import _serialize_atomic

    class _Ok:
        def serialize(self, destination, format):
            Path(destination).write_text("<a> <b> <c> .\n")

    output = tmp_path / "catalog.ttl"
    _serialize_atomic(_Ok(), output)
    assert output.read_text() == "<a> <b> <c> .\n"
    assert list(tmp_path.glob(".*tmp")) == []


@patch("dcat_ap_it_generator.ckan_client.check_portal", return_value=(True, "CKAN 2.10"))
@patch("dcat_ap_it_generator.ckan_client.count_datasets", return_value=1)
@patch("dcat_ap_it_generator.ckan_client.fetch_all_datasets")
def test_generate_survives_dataset_with_invalid_url(mock_fetch, mock_count, mock_check, tmp_path):
    """Un url CKAN con testo libero non deve far perdere il catalogo (issue #3)."""
    ds = {
        "id": "ds-bad", "title": "DS Bad", "metadata_created": "2024-01-01",
        "url": "SUAP Comuni aderenti piattaforma regionale",
        "resources": [{"id": "res-1", "package_id": "ds-bad", "name": "r",
                       "url": "https://ex.org/sparql?q=select+<x>", "format": "CSV"}],
    }
    mock_fetch.return_value = iter([ds])

    output = tmp_path / "out.ttl"
    config_path = _write_config(tmp_path)
    result = runner.invoke(
        app, ["generate", "--config", str(config_path), "--output", str(output)]
    )
    assert result.exit_code == 0, result.output
    assert output.exists()

    from rdflib import Graph, URIRef

    from dcat_ap_it_generator.namespaces import DCAT
    g = Graph(); g.parse(str(output), format="turtle")
    ds_uri = URIRef(f"{BASE_URL}/dataset/ds-bad")
    assert list(g.objects(ds_uri, DCAT.landingPage)) == [ds_uri]
    dl = list(g.objects(URIRef(f"{BASE_URL}/resource/res-1"), DCAT.downloadURL))
    assert len(dl) == 1 and "%3C" in str(dl[0])


def test_serialize_atomic_uses_unique_temp_names(tmp_path):
    """Due writer sullo stesso output non devono condividere il temporaneo."""
    from dcat_ap_it_generator.cli import _serialize_atomic

    seen = []

    class _Recording:
        def serialize(self, destination, format):
            seen.append(destination)
            Path(destination).write_text("<a> <b> <c> .\n")

    output = tmp_path / "catalog.ttl"
    _serialize_atomic(_Recording(), output)
    _serialize_atomic(_Recording(), output)

    assert len(set(seen)) == 2, "il path temporaneo non deve essere deterministico"
    assert all(Path(d).parent == tmp_path for d in seen), "temporaneo nella stessa directory"
    assert oct(output.stat().st_mode)[-3:] == "644"


# --- regole 89 e 158: dcat:byteSize ---

def _byte_size_violations(sizes: str) -> list[int]:
    """ID delle regole 89 e 158 violate da una distribuzione con i byteSize indicati."""
    from rdflib import Graph

    import dcat_ap_it_generator

    g = Graph().parse(format="turtle", data=f"""
        @prefix dcat: <http://www.w3.org/ns/dcat#> .
        @prefix dcatapit: <http://dati.gov.it/onto/dcatapit#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        <https://example.org/d> a dcatapit:Distribution ; dcat:byteSize {sizes} .
    """)
    rules = Path(dcat_ap_it_generator.__file__).parent / "rules"
    files = [f for n in (89, 158) for f in rules.glob(f"rule-{n}.*rq")]
    assert len(files) == 2
    return [int(row.Rule_ID) for f in files for row in g.query(f.read_text())]


def test_byte_size_rules_accept_valid_types():
    assert _byte_size_violations('"10"^^xsd:nonNegativeInteger') == []
    assert _byte_size_violations('"10"^^xsd:decimal') == []


def test_byte_size_rule_89_wrong_type():
    assert _byte_size_violations('"10 KB"') == [89]


def test_byte_size_rule_158_multiple_values():
    assert _byte_size_violations('"10"^^xsd:decimal, "20"^^xsd:decimal') == [158]
