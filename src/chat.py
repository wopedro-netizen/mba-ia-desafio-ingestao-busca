from dotenv import load_dotenv

from search import answer_question


def main() -> None:
    load_dotenv()

    print("Chat iniciado. Digite 'sair' para encerrar.")

    while True:
        question = input("\nPERGUNTA: ").strip()

        if not question:
            continue

        if question.lower() in {"sair", "exit", "quit"}:
            print("Ate logo.")
            break

        try:
            answer = answer_question(question)
        except Exception as exc:
            print(f"ERRO: {exc}")
            continue

        print(f"RESPOSTA: {answer}")


if __name__ == "__main__":
    main()

