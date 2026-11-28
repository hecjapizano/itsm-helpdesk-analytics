from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_PUBLIC_PATH = PROJECT_ROOT / "data" / "raw" / "helpdesk_anonymized.csv"
PROCESSED_PATH = PROJECT_ROOT / "data" / "processed" / "tickets_clean.parquet"

TAG_CATEGORY_RULES = [
    ("Onboarding / Offboarding", {"paz_y_salvo", "ingreso", "retiro", "backup"}),
    ("Conectividad y VPN", {"vpn", "red_wifi", "acceso_remoto"}),
    (
        "Identidad, Accesos y MFA",
        {"mfa_authenticator", "contrasena_desbloqueo", "accesos_permisos"},
    ),
    (
        "Software Especializado",
        {"reportes_regulatorios", "software_analisis", "erp_corporativo"},
    ),
    (
        "Correo y Microsoft 365",
        {"correo_outlook", "microsoft_365", "onedrive_sharepoint"},
    ),
    (
        "Hardware y Periféricos",
        {"hardware_pc", "perifericos", "prestamo_equipo", "impresora"},
    ),
    (
        "Instalación y Licenciamiento",
        {
            "instalacion_software",
            "licenciamiento",
            "herramientas_generales",
            "seguridad_intune",
        },
    ),
]

DAY_MAP = {
    0: "Lunes",
    1: "Martes",
    2: "Miércoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sábado",
    6: "Domingo",
}

CHANNEL_MAP = {
    "Selfservice": "Portal Self-Service",
    "Correo electronico": "Correo Electrónico",
}

COLUMN_NAMES = {
    "Ticket_ID": "ticket_id",
    "Solicitante_ID": "solicitante_id",
    "Etiquetas_Tecnicas": "etiquetas_tecnicas",
    "Longitud_Descripcion": "longitud_descripcion",
    "Vencimiento Solicitud": "estado_vencimiento",
    "Prioridad Solicitud": "prioridad",
    "Grupo Solicitud": "grupo",
    "Responsable_ID": "responsable_id",
    "Estado Solicitud": "estado",
    "Fecha Vencimiento Solicitud": "fecha_vencimiento",
    "Fecha Radicación Solicitud": "fecha_radicacion",
    "Fecha RadicaciÃ³n Solicitud": "fecha_radicacion",
    "Vía Solicitud": "canal",
    "VÃ­a Solicitud": "canal",
}

REQUIRED_COLUMNS = {
    "ticket_id",
    "solicitante_id",
    "etiquetas_tecnicas",
    "estado_vencimiento",
    "prioridad",
    "grupo",
    "responsable_id",
    "estado",
    "fecha_vencimiento",
    "fecha_radicacion",
    "canal",
}


def map_category(tag_str: object) -> str:
    """Devuelve la primera categoría técnica que coincide con las etiquetas."""
    if not isinstance(tag_str, str) or not tag_str.strip():
        return "Otras"

    tags = {
        tag.strip().lower()
        for tag in tag_str.replace(",", ";").split(";")
        if tag.strip()
    }
    for category, rule_tags in TAG_CATEGORY_RULES:
        if tags & rule_tags:
            return category
    return "Otras"


def validate_data(df: pd.DataFrame) -> None:
    """Valida el esquema y la consistencia básica de los tickets."""
    missing = sorted(REQUIRED_COLUMNS - set(df.columns))
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(missing)}")
    if df["ticket_id"].isna().any():
        raise ValueError("Existen ticket_id nulos")
    if not df["ticket_id"].is_unique:
        raise ValueError("ticket_id no es único")
    if df["fecha_vencimiento"].isna().any():
        raise ValueError("Existen fechas de vencimiento nulas o inválidas")
    if df["fecha_radicacion"].isna().any():
        raise ValueError("Existen fechas de radicación nulas o inválidas")
    if (df["fecha_vencimiento"] < df["fecha_radicacion"]).any():
        raise ValueError(
            "Existen fechas de vencimiento menores a la fecha de radicación"
        )


def run_etl() -> pd.DataFrame:
    """Normaliza el CSV público y guarda el conjunto de datos procesado."""
    df = pd.read_csv(RAW_PUBLIC_PATH, encoding="utf-8-sig").rename(
        columns=COLUMN_NAMES
    )

    text_columns = df.select_dtypes(include=["object", "string"]).columns
    df[text_columns] = df[text_columns].apply(
        lambda column: column.astype("string").str.strip()
    )
    df["etiquetas_tecnicas"] = df["etiquetas_tecnicas"].fillna("")
    df["canal"] = df["canal"].replace(CHANNEL_MAP)

    df["fecha_radicacion"] = pd.to_datetime(
        df["fecha_radicacion"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
    )
    df["fecha_vencimiento"] = pd.to_datetime(
        df["fecha_vencimiento"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
    )
    validate_data(df)

    df["categoria"] = df["etiquetas_tecnicas"].apply(map_category)
    df["esta_cerrado"] = df["estado"] == "Cerrada"
    df["cumplio_sla"] = df["estado_vencimiento"].map(
        {
            "Solucionada": True,
            "Cerrada fuera de plazo": False,
        }
    ).astype("boolean")
    df["ventana_sla_horas"] = (
        (df["fecha_vencimiento"] - df["fecha_radicacion"])
        .dt.total_seconds()
        .div(3600)
        .round(2)
    )
    df["anio_mes"] = df["fecha_radicacion"].dt.to_period("M").astype(str)
    df["dia_semana_num"] = df["fecha_radicacion"].dt.day_of_week
    df["dia_semana"] = df["dia_semana_num"].map(DAY_MAP)
    df["hora"] = df["fecha_radicacion"].dt.hour
    df["es_horario_laboral"] = (
        (df["dia_semana_num"] < 5) & df["hora"].between(8, 17)
    )

    df = df.sort_values("fecha_radicacion").reset_index(drop=True)
    PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PROCESSED_PATH, index=False)

    print(f"ETL completado: {len(df)} filas procesadas")
    print("Conteo por categoría:")
    print(df["categoria"].value_counts().to_string())
    return df


if __name__ == "__main__":
    run_etl()
