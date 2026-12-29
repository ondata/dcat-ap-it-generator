# AGENTS.md

Istruzioni per gli agenti di sviluppo che lavorano su questo repository.

## Comandi

```bash
uv sync --group dev        # dipendenze di sviluppo
uv run pytest              # tutti i test
uv run pytest tests/test_mapper.py::test_map_dataset_trentino   # un solo test
uv run ruff check .        # lint, bloccante in CI
uv run dcat-ap-it generate --config examples/config-messina.yml --dry-run
```

- Usare sempre `uv`, mai `pip` o `python3 -m pytest`.
- Dopo ogni modifica a versione o dipendenze in `pyproject.toml` eseguire `uv lock`: la CI usa `uv sync --locked` e fallisce se `uv.lock` non è allineato.
- La procedura di release è in `docs/release.md`.

## Architettura

CLI → client CKAN → mapper → grafo RDF → file Turtle.

- `cli.py`: app Typer con i comandi `generate`, `configure`, `validate`. `ckan_client`, `mapper` e `rdflib` si importano dentro le funzioni, per un avvio veloce.
- `ckan_client.py`: scorre le pagine di `package_search` e restituisce i dataset come dizionari. In caso di errore riprova una volta.
- `mapper.py`: logica principale. `build_catalog()` crea il grafo e chiama `map_dataset()`, che mappa anche le risorse con `map_distribution()`; `build_catalog_multi()` genera un sotto-catalogo per organizzazione.
- `namespaces.py`: unico punto in cui si definiscono i namespace RDF.
- `rules/`: regole di validazione SPARQL. I file `.suspended` non vengono eseguiti. Origine e suffissi sono spiegati in `docs/rules.md`.
- `licenses.yml`: corrispondenza fra licenze CKAN e URI europei.

## Convenzioni

- **Extras CKAN**: molti campi stanno in `dataset["extras"]`. Cercare prima al primo livello, poi con `_get_extra()`: `dataset.get("frequency") or _get_extra(dataset, "frequency")`.
- **Valori di ripiego obbligatori**: `dct:accessRights` è sempre `PUBLIC`; `dct:accrualPeriodicity` ripiega su `UNKNOWN`, `dct:modified` sulla data odierna, `dct:rightsHolder` sul publisher.
- **Contatto**: `dcat:contactPoint` si emette solo con un'email valida, perché `vcard:hasEmail` è obbligatoria.
- **URI da campi CKAN**: passano sempre da `_safe_uri()`. Un solo URI non valido blocca la serializzazione dell'intero catalogo.
- **Licenze**: la licenza del dataset non si propaga alle distribuzioni, che usano solo `license_type` della risorsa.
- **Doppio tipo RDF**: le entità dichiarano sia la classe `dcatapit` sia la superclasse, per esempio `DCATAPIT.Dataset` e `DCAT.Dataset`.
- **Output della CLI**: senza `--verbose`, `generate` chiude lo stdout con `generated <path>  datasets=N distributions=M duration=Xs`. È un formato letto da script: non cambiarlo. Gli errori vanno su stderr.
- **Test**: niente chiamate di rete. Usare o estendere i JSON in `tests/fixtures/`.

## Documentazione

- Ogni modifica rilevante va in `LOG.md`, voce più recente in alto, data `YYYY-MM-DD`.
- `docs/spec.md` descrive lo stato attuale, `docs/future-ideas.md` raccoglie le idee.
