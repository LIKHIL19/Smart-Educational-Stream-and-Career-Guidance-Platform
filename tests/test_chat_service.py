import os
import sys
import traceback

CURRENT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

from app.services.chat_service import ChatService


def main():
    service = None

    try:
        service = ChatService()

        # Change this query whenever you want to test another case
        query = "Can you tell me what is the career path for becoming a doctor after 10th grade?"

        print("\n" + "=" * 80)
        print("TEST QUERY")
        print("=" * 80)
        print(query)

        result = service.handle_query(query)

        print("\n" + "=" * 80)
        print("FINAL RESPONSE")
        print("=" * 80)
        print(result.get("response", ""))

        print("\n" + "=" * 80)
        print("PIPELINE DEBUG")
        print("=" * 80)
        print(f"Intent       : {result.get('intent')}")
        print(f"Route        : {result.get('route')}")
        print(f"In Domain    : {result.get('is_in_domain')}")
        print(f"Success      : {result.get('success')}")

        warnings = result.get("warnings", []) or []
        errors = result.get("errors", []) or []

        print("\nWarnings:")
        if warnings:
            for w in warnings:
                print(f"- {w}")
        else:
            print("None")

        print("\nErrors:")
        if errors:
            for e in errors:
                print(f"- {e}")
        else:
            print("None")

        print("\n" + "=" * 80)
        print("KG CONTEXT")
        print("=" * 80)
        print(result.get("kg_context", "") or "[EMPTY]")

        print("\n" + "=" * 80)
        print("RAG CONTEXT")
        print("=" * 80)
        rag_context = result.get("rag_context", "") or "[EMPTY]"
        print(rag_context[:3000])

        print("\n" + "=" * 80)
        print("METADATA")
        print("=" * 80)
        print(result.get("metadata", {}))

    except Exception as exc:
        print("\n" + "=" * 80)
        print("TEST FAILED WITH EXCEPTION")
        print("=" * 80)
        print(str(exc))
        print("\nTRACEBACK:\n")
        traceback.print_exc()

    finally:
        if service is not None:
            try:
                service.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()