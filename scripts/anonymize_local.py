from pathlib import Path
import hashlib
import re
import numpy as np
import pandas as pd

PRIVATE_CSV = Path("data/private/Data-helpdesk.csv")
PUBLIC_CSV = Path("data/raw/helpdesk_anonymized.csv")

# (nombre_etiqueta, patrón_regex) -> SOLO estas etiquetas saldrán al CSV público
SAFE_KEYWORDS = [
    ("paz_y_salvo", r"\bpaz\s*y\s*salvo\b"),
    ("ingreso", r"\bingreso\b|\bnuevo\s+colaborador\b|\binducci[oó]n\b"),
    ("retiro", r"\bretiro\b|\bdesvinculaci[oó]n\b"),
    ("backup", r"\bbackup\b"),
    ("vpn", r"\bvpn\b|\bforticlient\b"),
    ("red_wifi", r"\bwifi\b|\bwi-fi\b|\bred\b|\binternet\b|\bconexi[oó]n\b"),
    ("acceso_remoto", r"\bremoto\b|\banydesk\b|\bteamviewer\b"),
    ("mfa_authenticator", r"\bauthenti\w*\b|\bautenti\w*\b|\bokta\b|\bmfa\b|\btoken\b|\bcambio\s+de\s+cel\b"),
    ("contrasena_desbloqueo", r"\bcontrase[ñn]as?\b|\bpassword\b|\bdesbloqueo\b|\breestablec\w*\b|\brestablecer\b|\bpin\b"),
    ("accesos_permisos", r"\baccesos?\b|\bpermisos?\b|\bcarpetas?\b"),
    ("reportes_regulatorios", r"\bprevalidador\b|\bdian\b|\bxbrl\b"),
    ("software_analisis", r"\bidea\b|\bdatasnip+er\b|\bcaseware\b|\bleap\b|\btaxport\w*\b|\bsict\b"),
    ("erp_corporativo", r"\bsiigo\b|\bsap\b|\bsan\b|\bhelisa\b|\bworld\s*office\b|\bsiesa\b|\bbiable\b|\bcitrix\b|\bxitris\b"),
    ("correo_outlook", r"\bcorreos?\b|\boutlook\b|\bfirma\b|\bbuz[oó]n\b|\bpsts?\b|\badjunto\b"),
    ("microsoft_365", r"\bteams\b|\bexcel\b|\bword\b|\bpower\s*point\b|\boffice\b|\b365\b|\bcopilot\b"),
    ("onedrive_sharepoint", r"\bone\s*dr[iu]?ve\b|\bshare\s*point\b|\bdrive\b|\bsincronizaci[oó]n\b"),
    ("hardware_pc", r"\bcomputador\b|\bport[aá]til\b|\blaptop\b|\bpc\b|\bequipos?\b|\bbater[ií]a\b|\bcargador\b|\bbloqueado\b|\blentitud\b|\brendimiento\b"),
    ("perifericos", r"\bmouse\b|\bteclado\b|\btouchpad\b|\bmonitor\b|\bpantalla\b|\baudio\b|\bsonido\b|\bmicr[oó]fono\b|\baud[ií]fonos\b|\bc[aá]mara\b|\bdiadema\b"),
    ("prestamo_equipo", r"\bpr[eé]stamo\b|\bprestamo\b"),
    ("impresora", r"\bimpresor\w*\b|\bimpresi[oó]n\b"),
    ("instalacion_software", r"\binstalaci[oó]n\b|\bins?talar\b|\bdescargar?\b|\bactualizaci[oó]n\b|\baplicativo\w*\b|\baplicacion\w*\b"),
    ("licenciamiento", r"\blicencias?\b"),
    ("herramientas_generales", r"\badobe\b|\bpdf\b|\bchrome\b|\bjava\b|\bpython\b|\bpower\s*bi\b"),
    ("seguridad_intune", r"\bvulnerabilidades\b|\bintune\w*\b|\bdefender\b"),
]

def hash_id(value: str, prefix: str = "USR", salt: str = "itsm-portfolio-v1") -> str:
    """Normaliza el texto (strip y lower), aplica SHA-256 con salt y devuelve prefix + 8 chars en mayúscula."""
    normalized_value = str(value).strip().lower() if value is not None else ""
    normalized_value = normalized_value if normalized_value != "nan" else ""
    hash_object = hashlib.sha256((salt + normalized_value).encode("utf-8"))
    hash_hex = hash_object.hexdigest()
    return f"{prefix}{hash_hex[:8].upper()}"

def extract_safe_tags(text: str) -> str:
    """Convierte el texto a minúsculas, busca qué patrones de SAFE_KEYWORDS coinciden y los une con '; '."""
    text_lower = str(text).lower() if text is not None else ""
    if text_lower == "nan":
        text_lower = ""
    matched_tags = [tag for tag, pattern in SAFE_KEYWORDS if re.search(pattern, text_lower)]
    return "; ".join(matched_tags)

def anonymize_dataset() -> pd.DataFrame:
    # Leer el CSV privado y normalizar las columnas usadas para el procesamiento.
    df = pd.read_csv(PRIVATE_CSV, encoding="utf-8-sig")
    rng = np.random.default_rng(2026)
    df = df.sample(frac=0.93, random_state=2026).reset_index(drop=True)

    asunto = df["Asunto Solicitud"].fillna("")
    descripcion = df["Descripción Solicitud"].fillna("")
    texto_combinado = asunto.astype(str) + " " + descripcion.astype(str)
    original_radicacion = pd.to_datetime(
        df["Fecha Radicación Solicitud"], errors="raise"
    )
    original_vencimiento = pd.to_datetime(
        df["Fecha Vencimiento Solicitud"], errors="raise"
    )
    masked_radicacion = (
        original_radicacion
        - pd.Timedelta(days=546)
        + pd.to_timedelta(rng.uniform(-35, 35, len(df)), unit="m")
    )
    original_duration_seconds = (
        original_vencimiento - original_radicacion
    ).dt.total_seconds()
    masked_duration_seconds = np.maximum(
        original_duration_seconds * rng.uniform(0.92, 1.08, len(df)),
        1800,
    )
    masked_vencimiento = masked_radicacion + pd.to_timedelta(
        masked_duration_seconds, unit="s"
    )
    masked_description_length = np.maximum(
        np.rint(
            descripcion.astype(str).str.len()
            * rng.uniform(0.85, 1.15, len(df))
        ),
        10,
    ).astype(int)

    anon = pd.DataFrame({
        "Ticket_ID": [f"TKT-{i:04d}" for i in range(1, len(df) + 1)],
        "Solicitante_ID": df["Solicitante Solicitud"].fillna("").astype(str).map(hash_id),
        "Etiquetas_Tecnicas": texto_combinado.map(extract_safe_tags),
        "Longitud_Descripcion": masked_description_length,
        "Vencimiento Solicitud": df["Vencimiento Solicitud"],
        "Prioridad Solicitud": df["Prioridad Solicitud"],
        "Estado Solicitud": df["Estado Solicitud"],
        "Fecha Vencimiento Solicitud": masked_vencimiento.dt.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "Fecha Radicación Solicitud": masked_radicacion.dt.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "Vía Solicitud": df["Vía Solicitud"],
        "Grupo Solicitud": "Mesa de Ayuda N1",
        "Responsable_ID": "AGT_01",
    })

    PUBLIC_CSV.parent.mkdir(parents=True, exist_ok=True)
    anon.to_csv(PUBLIC_CSV, index=False, encoding="utf-8")
    return anon


if __name__ == "__main__":
    anon = anonymize_dataset()
    print(f"Guardado {len(anon)} filas")
    print(f"% de tickets con al menos una etiqueta: {100 * (anon['Etiquetas_Tecnicas'] != '').mean():.2f}%")