# Release

Procedura per pubblicare una nuova versione su GitHub e PyPI.

## Step

**1. Bump versione**

```bash
uv version X.Y.Z
```

Aggiorna insieme `pyproject.toml` e `uv.lock`. Se si modifica `pyproject.toml` a mano, eseguire poi `uv lock`: la CI usa `uv sync --locked` e fallisce se il lock non è allineato.

**2. Aggiornare LOG.md**

Aggiungere una sezione con la data corrente e i cambiamenti principali.

**3. Verifica e build**

```bash
uv sync --group dev --locked
uv run pytest
uv run ruff check .
uv build
```

Produce `dist/dcat_ap_it_generator-X.Y.Z-py3-none-any.whl` e `dist/dcat_ap_it_generator-X.Y.Z.tar.gz`.

**4. Commit e push**

```bash
git add pyproject.toml uv.lock LOG.md <altri file modificati>
git commit -m "feat/fix/...: descrizione, bump vX.Y.Z"
git push
```

Aspettare che la CI su `main` sia verde prima di proseguire.

**5. Tag**

```bash
git tag vX.Y.Z
git push origin vX.Y.Z
```

**6. GitHub release**

```bash
gh release create vX.Y.Z \
  dist/dcat_ap_it_generator-X.Y.Z.tar.gz \
  dist/dcat_ap_it_generator-X.Y.Z-py3-none-any.whl \
  --title "vX.Y.Z" \
  --notes "- punto 1
- punto 2"
```

**7. Pubblicazione su PyPI**

```bash
twine upload dist/dcat_ap_it_generator-X.Y.Z*
```

**8. Aggiornamento CLI locale**

```bash
uv tool install -e . --reinstall
```
