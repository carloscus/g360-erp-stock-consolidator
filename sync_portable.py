"""sync_portable.py - Sincroniza el proyecto con la carpeta portable."""
import os
import shutil
from pathlib import Path


# Archivos raíz que el portable recibe igual que el origen. Sirven de inventario
# para decidir qué nombres es seguro borrar del portable cuando ya no están en
# el origen. Quedan excluidos a propósito:
#   - launch.vbs / create_shortcut.vbs / launch*.bat: el portable conserva
#     SUS versiones (apuntan a launch.bat, no a run.bat).
#   - README.md, build-portable.bat, skill.json: no pertenecen al portable
#     (usa README_PORTABLE.txt trackeado).
FILES_TO_SYNC = [
    "run.py",
    "run.bat",
    "pyproject.toml", "requirements.txt",
    ".env.example", "uv.lock",
]


def _nombre_gestionado_por_sync(item: str) -> bool:
    """Un nombre es borrable solo si el origen lo provee o el sync lo administra.

    Así nunca se borran artefactos propios de la app portable
    (p. ej. portable/run_log.txt, *.log) que no provienen del origen.
    """
    if item in FILES_TO_SYNC:
        return True
    if item in ("assets", "g360_flet", "src"):
        return True
    return False


def sync_dir(src: str, dst: str) -> None:
    if not os.path.exists(src):
        return
    if not os.path.exists(dst):
        os.makedirs(dst)
    for item in os.listdir(dst):
        dst_item = os.path.join(dst, item)
        src_item = os.path.join(src, item)
        if not os.path.exists(src_item):
            # Solo se borra lo que el sync administra. Los archivos untracked
            # del portable (ej. run_log.txt) se protegen intencionalmente.
            if not _nombre_gestionado_por_sync(item):
                continue
            if os.path.isdir(dst_item):
                shutil.rmtree(dst_item)
                print(f"Eliminado obsoleto: {dst_item}")
            else:
                os.remove(dst_item)
                print(f"Eliminado obsoleto: {dst_item}")
    for item in os.listdir(src):
        src_item = os.path.join(src, item)
        dst_item = os.path.join(dst, item)
        if os.path.isdir(src_item):
            if item == "__pycache__":
                continue
            sync_dir(src_item, dst_item)
        else:
            # El portable no recibe tests de src (src/test_*.py).
            if os.path.basename(src_item).startswith("test_"):
                continue
            if (not os.path.exists(dst_item) or
                    os.stat(src_item).st_mtime != os.stat(dst_item).st_mtime or
                    os.stat(src_item).st_size != os.stat(dst_item).st_size):
                shutil.copy2(src_item, dst_item)
                print(f"Sincronizado: {src_item} -> {dst_item}")


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    portable_dir = os.path.join(base_dir, "portable")

    if not os.path.exists(portable_dir):
        print(f"Error: No se encontro la carpeta portable '{portable_dir}'")
        return

    print("Iniciando sincronizacion con la version portable...")

    for filename in FILES_TO_SYNC:
        src_file = os.path.join(base_dir, filename)
        dst_file = os.path.join(portable_dir, filename)
        if os.path.exists(src_file):
            shutil.copy2(src_file, dst_file)
            print(f"Copiado: {filename} -> portable/")
        else:
            print(f"Omitido (no existe en origen): {filename}")

    sync_dir(os.path.join(base_dir, "src"), os.path.join(portable_dir, "src"))
    sync_dir(os.path.join(base_dir, "assets"), os.path.join(portable_dir, "assets"))
    sync_dir(os.path.join(base_dir, "g360_flet"), os.path.join(portable_dir, "g360_flet"))

    for pyc in Path(portable_dir).rglob("__pycache__"):
        shutil.rmtree(pyc)

    print("\nSincronizacion finalizada con exito!")


if __name__ == "__main__":
    main()
