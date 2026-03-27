import os
import sys
import json
import logging
import pandas as pd


def get_logger(name):
    """
    Configura y retorna un logger estandarizado para consola.
    Formato: [YYYY-MM-DD HH:MM:SS] [LEVEL] [script_name] - Mensaje
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter(
            '[%(asctime)s] [%(levelname)s] [%(name)s] - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(formatter)
        logger.addHandler(ch)
    return logger


def safe_read_csv(filepath, sep=",", decimal=".", encoding="utf-8", logger=None):
    """
    Lee un CSV con fallback a latin-1 si falla UTF-8.
    Retorna DataFrame o None si no se puede leer.
    """
    _log = logger or logging.getLogger(__name__)
    if not os.path.exists(filepath):
        _log.error(f"Archivo no encontrado: {filepath}")
        return None
    try:
        df = pd.read_csv(filepath, sep=sep, decimal=decimal, encoding=encoding)
        _log.info(f"CSV leido exitosamente (UTF-8): {filepath} — {len(df)} filas")
        return df
    except UnicodeDecodeError:
        _log.warning(f"UTF-8 fallo para {filepath}. Intentando latin-1...")
        try:
            df = pd.read_csv(filepath, sep=sep, decimal=decimal, encoding="latin-1")
            _log.info(f"CSV leido (latin-1): {filepath} — {len(df)} filas")
            return df
        except Exception as e:
            _log.error(f"No se pudo leer CSV con latin-1: {e}")
            return None
    except Exception as e:
        _log.error(f"Error leyendo CSV {filepath}: {e}")
        return None


def safe_read_json(filepath, logger=None):
    """
    Lee un archivo JSON y retorna lista/dict, o None si falla.
    Soporta tanto array raiz como objeto raiz con clave 'transactions'.
    """
    _log = logger or logging.getLogger(__name__)
    if not os.path.exists(filepath):
        _log.error(f"Archivo JSON no encontrado: {filepath}")
        return None
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Normalizar a lista de registros
        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            # Intentar extraer la primera lista encontrada
            for v in data.values():
                if isinstance(v, list):
                    records = v
                    break
            else:
                records = [data]
        else:
            records = [data]
        _log.info(f"JSON leido exitosamente: {filepath} — {len(records)} registros")
        return records
    except Exception as e:
        _log.error(f"Error leyendo JSON {filepath}: {e}")
        return None


def safe_read_parquet(filepath, logger=None):
    """
    Lee un Parquet con manejo seguro de excepciones.
    Retorna DataFrame o None si falla o no existe.
    """
    _log = logger or logging.getLogger(__name__)
    if not os.path.exists(filepath):
        _log.warning(f"Parquet no encontrado: {filepath}")
        return None
    try:
        df = pd.read_parquet(filepath)
        _log.info(f"Parquet leido: {filepath} — {len(df)} filas")
        return df
    except Exception as e:
        _log.error(f"Error leyendo Parquet {filepath}: {e}")
        return None
