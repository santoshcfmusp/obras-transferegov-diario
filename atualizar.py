"""Atualiza a base pública de obras do Transferegov usando apenas a biblioteca padrão."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


BASE = "https://api-publica.transferegov.gestao.gov.br/downloads/dadosgov"
FILES = {
    "convenio": "siconv_convenio.zip",
    "projeto": "siconv_projeto_basico_acffo_modulo_empresas.zip",
    "aio": "siconv_inst_cont_proposta_aio_modulo_empresas.zip",
}
REQUIRED = {
    "convenio": {
        "NR_CONVENIO", "ID_PROPOSTA", "SITUACAO_CONTRATACAO",
        "MOTIVO_SUSPENSAO", "DATA_SUSPENSIVA", "DATA_RETIRADA_SUSPENSIVA",
    },
    "projeto": {
        "ID_ACFFO", "ID_PROPOSTA", "APELIDO_EMPREENDIMENTO_PROJETO_BASICO",
    },
    "aio": {
        "ID_PROPOSTA", "ID_AIO_INSTRUMENTO_CONTRATUAL",
        "SITUACAO_AIO_INSTRUMENTO_CONTRATUAL",
        "DATA_EMISSAO_AIO_INSTRUMENTO_CONTRATUAL",
    },
}
OUTPUT_COLUMNS = [
    "NR_INSTRUMENTO", "ID_PROPOSTA", "ID_ACFFO", "APELIDO_EMPREENDIMENTO",
    "SITUACAO_CONTRATACAO", "MOTIVO_SUSPENSAO", "DATA_LIMITE_SUSPENSIVA",
    "DATA_RETIRADA_SUSPENSIVA", "ID_AIO", "SITUACAO_AIO",
    "DATA_EMISSAO_AIO",
]


def download(name: str) -> bytes:
    url = f"{BASE}/{name}"
    last_error = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "obras-transferegov/1.0"})
            with urllib.request.urlopen(req, timeout=180) as response:
                content = response.read()
            if not content.startswith(b"PK"):
                raise ValueError(f"{name}: resposta não é um arquivo ZIP")
            return content
        except (OSError, urllib.error.URLError, ValueError) as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Falha ao baixar {url}: {last_error}")


def read_csv_archive(content: bytes, key: str) -> list[dict[str, str]]:
    expected = FILES[key].replace(".zip", ".csv")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = [n for n in archive.namelist() if Path(n).name == expected]
        if len(names) != 1:
            raise ValueError(f"{key}: CSV esperado não encontrado uma única vez")
        with archive.open(names[0]) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
            reader = csv.DictReader(text, delimiter=";")
            if not reader.fieldnames or not REQUIRED[key].issubset(reader.fieldnames):
                missing = REQUIRED[key] - set(reader.fieldnames or [])
                raise ValueError(f"{key}: colunas ausentes: {sorted(missing)}")
            rows = list(reader)
    if not rows:
        raise ValueError(f"{key}: arquivo sem registros")
    return rows


def build(convenios, projetos, aios):
    by_proposta_convenio = defaultdict(list)
    by_proposta_aio = defaultdict(list)
    for row in convenios:
        by_proposta_convenio[row["ID_PROPOSTA"].strip()].append(row)
    for row in aios:
        by_proposta_aio[row["ID_PROPOSTA"].strip()].append(row)

    result = []
    for projeto in projetos:
        proposta = projeto["ID_PROPOSTA"].strip()
        if not proposta:
            raise ValueError("Projeto básico sem ID_PROPOSTA")
        for convenio in by_proposta_convenio[proposta] or [{}]:
            for aio in by_proposta_aio[proposta] or [{}]:
                result.append({
                    "NR_INSTRUMENTO": convenio.get("NR_CONVENIO", ""),
                    "ID_PROPOSTA": proposta,
                    "ID_ACFFO": projeto["ID_ACFFO"],
                    "APELIDO_EMPREENDIMENTO": projeto["APELIDO_EMPREENDIMENTO_PROJETO_BASICO"],
                    "SITUACAO_CONTRATACAO": convenio.get("SITUACAO_CONTRATACAO", ""),
                    "MOTIVO_SUSPENSAO": convenio.get("MOTIVO_SUSPENSAO", ""),
                    "DATA_LIMITE_SUSPENSIVA": convenio.get("DATA_SUSPENSIVA", ""),
                    "DATA_RETIRADA_SUSPENSIVA": convenio.get("DATA_RETIRADA_SUSPENSIVA", ""),
                    "ID_AIO": aio.get("ID_AIO_INSTRUMENTO_CONTRATUAL", ""),
                    "SITUACAO_AIO": aio.get("SITUACAO_AIO_INSTRUMENTO_CONTRATUAL", ""),
                    "DATA_EMISSAO_AIO": aio.get("DATA_EMISSAO_AIO_INSTRUMENTO_CONTRATUAL", ""),
                })
    if not result:
        raise ValueError("Nenhuma obra resultou do cruzamento")
    result.sort(key=lambda r: (r["ID_PROPOSTA"], r["ID_ACFFO"], r["NR_INSTRUMENTO"], r["ID_AIO"]))
    return result


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
        temp_name = temp.name
    os.replace(temp_name, path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-zip-dir", type=Path, help="Usa ZIPs existentes para validação local")
    parser.add_argument("--output-dir", type=Path, default=Path("dados"))
    args = parser.parse_args()

    source_bytes = {}
    rows = {}
    for key, name in FILES.items():
        content = (args.local_zip_dir / name).read_bytes() if args.local_zip_dir else download(name)
        source_bytes[key] = content
        rows[key] = read_csv_archive(content, key)
        print(f"{key}: {len(rows[key])} registros", flush=True)

    joined = build(rows["convenio"], rows["projeto"], rows["aio"])
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=OUTPUT_COLUMNS, delimiter=";", lineterminator="\n")
    writer.writeheader()
    writer.writerows(joined)
    csv_bytes = buffer.getvalue().encode("utf-8-sig")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status = {
        "ultima_execucao_utc": now,
        "linhas_consolidadas": len(joined),
        "fontes": {
            key: {"arquivo": FILES[key], "linhas": len(rows[key]),
                  "sha256_zip": hashlib.sha256(source_bytes[key]).hexdigest()}
            for key in FILES
        },
    }
    atomic_write(args.output_dir / "lista_obras.csv", csv_bytes)
    atomic_write(args.output_dir / "status.json", (json.dumps(status, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"Concluído: {len(joined)} linhas em {args.output_dir / 'lista_obras.csv'}", flush=True)


if __name__ == "__main__":
    main()
