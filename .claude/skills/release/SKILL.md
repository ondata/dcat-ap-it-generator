---
name: release
description: Pubblica una nuova versione di dcat-ap-it-generator su GitHub e PyPI, con conferma prima dei passi irreversibili.
disable-model-invocation: true
argument-hint: "[X.Y.Z]"
---

# Release

Versione richiesta: $ARGUMENTS

La procedura, con i comandi, è in `docs/release.md`: leggila ed eseguila nell'ordine. Se i due testi divergono, vale quella per i comandi e questa per le conferme.

## Prima di iniziare

- Se la versione non è indicata, guarda i commit dall'ultimo tag, proponine una e aspetta la risposta.
- Fermati e segnalalo se il branch non è `main`, se `main` non è allineato a `origin/main`, se ci sono modifiche non committate a file tracciati, o se il tag o la versione su PyPI esistono già.
- Non aggiungere al commit file non tracciati che non fanno parte della release: elencali e basta.

## Conferme

1. **Prima del commit e del push su `main`**: mostra il diff, l'esito di test, ruff e build, e le note di release. Aspetta il via.
2. **Dopo il push**: aspetta che la CI sia verde sul commit di release. Se fallisce, fermati: niente tag.
3. **Prima di tag, release GitHub e PyPI**: chiedi un secondo via. Una versione caricata su PyPI non si può sostituire.

## Alla fine

Verifica che la versione risulti su GitHub (`gh release view vX.Y.Z`) e su PyPI, e riporta i link. Se un passo fallisce a metà, di' con precisione cosa è già pubblicato e cosa no.
