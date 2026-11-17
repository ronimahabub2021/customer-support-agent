from app.core.model_router import generate_response

if __name__ == "__main__":
    prompt = """
    You are ShopBD customer support assistant.

    A customer asks:
    What is your delivery policy?

    Give a short professional answer.
    If you don't know the actual policy,
    don't invent one.
    """

    try:
        response = generate_response(prompt)

        print("\n===== GEMINI RESPONSE =====\n")
        print(response)

    except Exception as error:
        print("\n===== GEMINI ERROR =====")
        print(error)
