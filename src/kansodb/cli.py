import argparse
import json

from kansodb.query_languaje import KansoDBQuery


def main() -> None:
    parser = argparse.ArgumentParser(description="KansoDBLite CLI")
    parser.add_argument("db", help="Ruta del archivo .kdb")
    parser.add_argument("-p", "--password", help="Ruta del archivo .kdb")
    parser.add_argument("-e", "--encrypted", help="Ruta del archivo .kdb")
    parser.add_argument("-c", "--compressed", help="Ruta del archivo .kdb")
    args = parser.parse_args()

    is_encrypted = args.encrypted.lower() == "true" if args.encrypted is not None else False
    is_compressed = args.compressed.lower() == "true" if args.compressed is not None else False

    try:
        db = KansoDBQuery(
            args.db,
            password=args.password if args.password else None,
            encrypted=is_encrypted if args.encrypted and args.password else False,
            compressed=is_compressed if args.compressed else False
        )
    except (OSError, ValueError) as error:
        print(f"No se pudo abrir la base: {error}")
        return

    print("KansoDBLite CLI — escribe HELP para ver comandos o EXIT para salir")

    while True:
        try:
            query = input("kdb> ").strip()

            if query.upper() in {"EXIT", "QUIT", "SALIR"}:
                break

            if query.upper() == "HELP":
                print("""
SET coleccion.objeto {"campo": "valor"} [SCHEMA nombre]
GET coleccion.objeto
DEFINE SCHEMA nombre {"campo": "tipo"}
FIND coleccion {"campo": "valor"}
FINDALL coleccion {"campo": "valor"}
UPDATE coleccion.objeto {"campo": "nuevo valor"}
DELETE coleccion.objeto
SAVE
EXIT
""")
                continue

            if not query:
                continue

            result = db.execute(query)
            print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

        except (ValueError, TypeError, OSError) as error:
            print(f"Error: {error}")
        except KeyboardInterrupt:
            print()
            break

    print("CLI cerrada.")


if __name__ == "__main__":
    main()
