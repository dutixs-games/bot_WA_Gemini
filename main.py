import google.generativeai as genai
from flask import Flask, request, jsonify
import requests
import os
import fitz
import logging

# Configure o logging para ver os erros no console da Vercel
logging.basicConfig(level=logging.INFO)

app = Flask(__name__)

# Suas variáveis de ambiente e configurações do GenAI
wa_token = os.environ.get("WA_TOKEN")
genai.configure(api_key=os.environ.get("GEN_API"))
phone_id = os.environ.get("PHONE_ID")
phone = os.environ.get("PHONE_NUMBER")
name = "Rain2gold"
bot_name = "Giga Chad"
model_name = "gemini-2.5-pro" 

generation_config = {
    "temperature": 1,
    "top_p": 0.95,
    "top_k": 0,
    "max_output_tokens": 8192,
}

safety_settings = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "NONE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "NONE"},
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "NONE"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "NONE"},
]

model = genai.GenerativeModel(model_name=model_name,
                              generation_config=generation_config,
                              safety_settings=safety_settings)

convo = model.start_chat(history=[])

convo.send_message(f'''I am using Gemini api for using you as a personal bot in whatsapp,
                       to assist me in various tasks.
                       So from now you are "{bot_name}" created by {name} ( Yeah it's me, my name is {name}).
                       And don't give any response to this prompt.
                       This is the information I gave to you about your new identity as a pre-prompt.
                       This message always gets executed when i run this bot script.
                       So reply to only the prompts after this. Remeber your new identity is {bot_name}.''')

def send(answer, phone_number):
    url = f"https://graph.facebook.com/v23.0/{phone_id}/messages"
    headers = {
        'Authorization': f'Bearer {wa_token}',
        'Content-Type': 'application/json'
    }
    data = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "text",
        "text": {"body": f"{answer}"},
    }
    response = requests.post(url, headers=headers, json=data)
    logging.info(f"Resposta da API do WhatsApp: {response.status_code} - {response.text}")
    return response

def remove(*file_paths):
    for file in file_paths:
        if os.path.exists(file):
            os.remove(file)

# A rota principal deve ser a raiz "/"
@app.route("/", methods=["GET", "POST"])
def webhook():
    if request.method == "GET":
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")
        if mode == "subscribe" and token == "BOT":
            return challenge, 200
        else:
            return "Failed", 403

    elif request.method == "POST":
        try:
            data = request.get_json()["entry"][0]["changes"][0]["value"]["messages"][0]
            from_number = data["from"]

            if data["type"] == "text":
                prompt = data["text"]["body"]
                convo.send_message(prompt)
                send(convo.last.text, from_number)

            else:
                media_url_endpoint = f'https://graph.facebook.com/v18.0/{data[data["type"]]["id"]}/'
                headers = {'Authorization': f'Bearer {wa_token}'}
                media_response = requests.get(media_url_endpoint, headers=headers)
                media_url = media_response.json()["url"]
                media_download_response = requests.get(media_url, headers=headers)

                temp_dir = "/tmp"
                if not os.path.exists(temp_dir):
                    os.makedirs(temp_dir)

                filename = ""
                if data["type"] == "audio":
                    filename = os.path.join(temp_dir, "temp_audio.mp3")
                elif data["type"] == "image":
                    filename = os.path.join(temp_dir, "temp_image.jpg")
                
                if filename:
                    with open(filename, "wb") as temp_media:
                        temp_media.write(media_download_response.content)

                    file_to_upload = genai.upload_file(path=filename, display_name="tempfile")
                    response = model.generate_content(["What is this", file_to_upload])
                    answer = response.text
                    
                    convo.send_message(f"This is an voice/image message from user transcribed by an llm model, reply to the user based on the transcription: {answer}")
                    send(convo.last.text, from_number)
                    remove(filename)

                elif data["type"] == "document":
                    doc = fitz.open(stream=media_download_response.content, filetype="pdf")
                    for i, page in enumerate(doc):
                        destination = os.path.join(temp_dir, f"temp_image_{i}.jpg")
                        pix = page.get_pixmap()
                        pix.save(destination)
                        
                        file_to_upload = genai.upload_file(path=destination, display_name=f"tempfile_{i}")
                        response = model.generate_content(["What is this", file_to_upload])
                        answer = response.text
                        
                        convo.send_message(f"This message is created by an llm model based on the image prompt of user, reply to the user based on this: {answer}")
                        send(convo.last.text, from_number)
                        remove(destination)
                else:
                    send("This format is not Supported by the bot ☹", from_number)

        except Exception as e:
            # Registra o erro para que você possa vê-lo nos logs da Vercel
            logging.error(f"Erro no webhook: {e}")
            logging.error(request.get_data())

        return jsonify({"status": "ok"}), 200

# Remova a rota "/index" e o app.run se estiver fazendo deploy na Vercel
# if __name__ == "__main__":
#     app.run(debug=True, port=8000)