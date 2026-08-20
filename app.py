from flask import Flask, request, jsonify, send_from_directory
import json
import os

app = Flask(__name__)

FILE = "knowledge.json"


# ==================================================
# ЗАГРУЗКА ПАМЯТИ
# ==================================================

if os.path.exists(FILE):
    try:
        with open(FILE, "r", encoding="utf-8") as f:
            knowledge = json.load(f)
    except:
        knowledge = {}
else:
    knowledge = {}


# Старый формат файла тоже поддерживается
if "questions" not in knowledge:
    old_knowledge = knowledge

    knowledge = {
        "questions": old_knowledge,
        "contexts": {}
    }

if "contexts" not in knowledge:
    knowledge["contexts"] = {}


# ==================================================
# ТЕКУЩИЙ КОНТЕКСТ ДИАЛОГА
# ==================================================

conversation = []


# Если модель задала неизвестный вопрос,
# здесь временно хранится вопрос,
# на который пользователь должен дать ответ.
waiting_for_answer = None


# ==================================================
# НОРМАЛИЗАЦИЯ ТЕКСТА
# ==================================================

def normalize(text):
    return " ".join(text.lower().strip().split())


# ==================================================
# СОХРАНЕНИЕ ПАМЯТИ
# ==================================================

def save_knowledge():

    with open(FILE, "w", encoding="utf-8") as f:

        json.dump(
            knowledge,
            f,
            ensure_ascii=False,
            indent=4
        )


# ==================================================
# ГЛАВНАЯ СТРАНИЦА
# ==================================================

@app.route("/")
def index():

    return send_from_directory(
        ".",
        "index.html"
    )


# ==================================================
# ПОЛУЧЕНИЕ ВОПРОСА
# ==================================================

@app.route("/ask", methods=["POST"])
def ask():

    global waiting_for_answer

    data = request.get_json()

    question = data.get(
        "question",
        ""
    ).strip()

    if not question:

        return jsonify({
            "error": "Вопрос пустой"
        })


    normalized_question = normalize(
        question
    )


    # ==================================================
    # 1. ЕСЛИ МЫ ЖДАЛИ ОТВЕТ НА НЕИЗВЕСТНЫЙ ВОПРОС
    # ==================================================

    if waiting_for_answer is not None:

        original_question = waiting_for_answer

        waiting_for_answer = None

        # Запоминаем обычный вопрос
        knowledge["questions"][
            normalize(original_question)
        ] = question

        save_knowledge()

        # Добавляем ответ в разговор
        conversation.append({
            "role": "user",
            "text": question
        })

        conversation.append({
            "role": "model",
            "text": "Запомнила! Ответ: " + question
        })

        return jsonify({
            "known": True,
            "answer": "Запомнила! Ответ: " + question
        })


    # ==================================================
    # 2. ДОБАВЛЯЕМ СООБЩЕНИЕ ПОЛЬЗОВАТЕЛЯ
    # ==================================================

    conversation.append({
        "role": "user",
        "text": question
    })


    # ==================================================
    # 3. ПРОВЕРЯЕМ КОНТЕКСТ
    # ==================================================

    previous_model_message = None

    # Ищем последнюю реплику модели
    for message in reversed(
        conversation[:-1]
    ):

        if message["role"] == "model":

            previous_model_message = message["text"]

            break


    if previous_model_message is not None:

        context_key = (
            normalize(previous_model_message)
            + "|||"
            + normalized_question
        )


        if context_key in knowledge["contexts"]:

            answer = knowledge["contexts"][
                context_key
            ]

            conversation.append({
                "role": "model",
                "text": answer
            })

            return jsonify({
                "known": True,
                "answer": answer
            })


    # ==================================================
    # 4. ПРОВЕРЯЕМ ОБЫЧНЫЙ ВОПРОС
    # ==================================================

    if normalized_question in knowledge["questions"]:

        answer = knowledge["questions"][
            normalized_question
        ]

        conversation.append({
            "role": "model",
            "text": answer
        })

        return jsonify({
            "known": True,
            "answer": answer
        })


    # ==================================================
    # 5. НЕИЗВЕСТНЫЙ ВОПРОС
    # ==================================================

    waiting_for_answer = question

    # ВАЖНО:
    # сообщение "я не знаю" НЕ добавляем
    # в conversation как настоящую реплику модели.

    return jsonify({
        "known": False,
        "message": "Я пока не знаю ответа на это."
    })


# ==================================================
# ОБУЧЕНИЕ ЧЕРЕЗ КНОПКУ
# ==================================================

@app.route("/teach", methods=["POST"])
def teach():

    global waiting_for_answer

    data = request.get_json()

    question = data.get(
        "question",
        ""
    ).strip()

    answer = data.get(
        "answer",
        ""
    ).strip()


    if not question or not answer:

        return jsonify({
            "error": "Вопрос или ответ пустой"
        })


    normalized_question = normalize(
        question
    )


    # ==================================================
    # ПРОВЕРЯЕМ, БЫЛ ЛИ КОНТЕКСТ
    # ==================================================

    previous_model_message = None

    for message in reversed(
        conversation
    ):

        if message["role"] == "model":

            previous_model_message = message["text"]

            break

        if message["role"] == "user":

            break


    # ==================================================
    # КОНТЕКСТНОЕ ОБУЧЕНИЕ
    # ==================================================

    if previous_model_message is not None:

        context_key = (
            normalize(previous_model_message)
            + "|||"
            + normalized_question
        )

        knowledge["contexts"][
            context_key
        ] = answer


    # ==================================================
    # ОБЫЧНОЕ ОБУЧЕНИЕ
    # ==================================================

    else:

        knowledge["questions"][
            normalized_question
        ] = answer


    # ==================================================
    # СОХРАНЯЕМ
    # ==================================================

    save_knowledge()


    # Сбрасываем ожидание
    waiting_for_answer = None


    # Добавляем в контекст
    conversation.append({
        "role": "user",
        "text": question
    })

    conversation.append({
        "role": "model",
        "text": answer
    })


    return jsonify({
        "success": True,
        "message": "Я запомнила этот ответ!"
    })


# ==================================================
# ОЧИСТКА КОНТЕКСТА
# ==================================================

@app.route("/clear", methods=["POST"])
def clear():

    global waiting_for_answer

    conversation.clear()

    waiting_for_answer = None

    return jsonify({
        "success": True,
        "message": "Контекст очищен."
    })


# ==================================================
# ЗАПУСК FLASK
# ==================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )