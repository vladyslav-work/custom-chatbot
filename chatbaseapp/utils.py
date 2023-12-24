import re, jwt, datetime, os, json
from django.conf import settings
from .models import ( User, Verification)
from dotenv import load_dotenv
from django.http import (JsonResponse, HttpResponse)
from dateutil.relativedelta import relativedelta

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID')
PORKBUN_USERNAME = os.getenv("PORKBUN_USERNAME")
PORKBUN_PASSWORD = os.getenv('PORKBUN_PASSWORD')
EMAIL_ADDRESS = os.getenv('EMAIL_ADDRESS')


persist_directory = os.path.join(settings.MEDIA_ROOT, 'chromadb')


# convert openai response to html
def replace_markdown_bold_with_html(text):
    # Replace bold markdown with <strong> HTML tags
    new_text = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', text, flags=re.DOTALL)
    # Replace italic markdown with <i> HTML tags (avoiding matches within <strong> tags)
    new_text = re.sub(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', r'<i>\1</i>', new_text, flags=re.DOTALL)
    # Replace multiline code block markdown with <code> HTML tags
    new_text = re.sub(r'\`\`\`([\s\S]*?)\`\`\`', r'<code>\1</code>', new_text)
    return new_text

# get token
def generate_jwt_token(email, password):
    payload = {
        'email': email,
        'password': password,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(days=1),  # Token expiration time
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
    return token

# send verify mail
def send_verify_mail(user_email, token):
    try:
        # Set up SMTP server credentials
        smtp_server = 'smtp.porkbun.com'
        port = 587  # TLS port

        # Sender and recipient details
        sender_email = EMAIL_ADDRESS
        receiver_email = user_email
        username = PORKBUN_USERNAME
        password = PORKBUN_PASSWORD  # Your Gmail account password

        # Create a multipart message object
        message = MIMEMultipart()
        message['From'] = sender_email
        message['To'] = receiver_email
        message['Subject'] = 'Confirm Your Email - Search RTB'

        # Add email body
        mail_body=f'<table style="color:#000000; margin-top: 1.5rem; margin-right: 1rem; background-clip: padding-box; box-shadow: 0 0.125rem 0.625rem 0 rgba(76, 78, 100, 0.22); border-radius: 0.625rem; width: 100%; box-sizing: border-box;"><tbody><tr><td style="padding: 1.5rem; text-align: center; font-size: 24pt;">Welcome!</td></tr><tr><td style="padding-left: 1rem; padding-right: 1rem;">Thank you for signing up with Search RTB.</td></tr><tr><td style="padding-left: 1rem; padding-right: 1rem;">To begin your Search RTB journey, please confirm your signup.</td></tr><tr><td style="padding-left: 1rem; padding-right: 1rem;">Click the following button to confirm your signup:</td></tr><tr><td style="text-align: center; padding: 0.5rem;"><a type="button" style="padding: 0.5rem; padding-left: 1rem; padding-right: 1rem; display: inline-block; color: #fff; background-color: #666cff; border-color: #666cff; text-transform: uppercase; letter-spacing: 0.4px; box-shadow: 0px 4px 8px -4px rgba(76, 78, 100, 0.42); border-radius: 0.5rem; text-decoration: none;" href="https://pdfcake.com/verify/{token}">Confirm</a></td></tr><tr><td style="padding-left: 1rem; padding-right: 1rem;">Sincerely yours,</td></tr><tr><td style="padding-left: 1rem; padding-right: 1rem; padding-bottom: 1.5rem;">Search RTB Team</td></tr></tbody></table>'
        message.attach(MIMEText(mail_body, 'html'))

        print('message')

        # Connect to the SMTP server, start TLS encryption, and login
        server = smtplib.SMTP(smtp_server, port)
        server.starttls()

        print('created')

        server.login(username, password)

        print('logged in')

        # Send the email
        server.sendmail(sender_email, receiver_email, message.as_string())

        print('sent')
        server.quit()
        return True
    except Exception as e:
        print('sent error', e)
        return False


from langchain.vectorstores import Chroma
from langchain.document_loaders import PyMuPDFLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings.openai import OpenAIEmbeddings


# Create chromdb for each document when uploading
def read(user_id, document_id):
    document = Document.objects.get(id=document_id)
    file_path = os.path.join(settings.MEDIA_ROOT, document.file.path)
    documents = []
    if document.need_ocr:
        text_path = get_ocr_text(file_path)
        file_loader = TextLoader(text_path)
        documents = file_loader.load()
        print(text_path)
        os.remove(text_path)
    else: 
        file_loader = PyMuPDFLoader(file_path)
        documents = file_loader.load()
    text_splitter = RecursiveCharacterTextSplitter(['\n\n', '\n', ' '], chunk_size=1000, chunk_overlap=20)
    docs = text_splitter.split_documents((documents))
    embeddings = OpenAIEmbeddings(openai_api_key=OPENAI_API_KEY)
    if not os.path.exists(persist_directory):
        os.makedirs(persist_directory)
    try:
        db = Chroma.from_documents(docs, embeddings, persist_directory=persist_directory)
        db.persist()
    except:
        print('============ Empty PDF ==============')
    return persist_directory

from langchain.chains import ConversationalRetrievalChain
from langchain.memory import ConversationBufferWindowMemory
from langchain.prompts import PromptTemplate
from langchain.embeddings.openai import OpenAIEmbeddings
from langchain.vectorstores import Chroma
from langchain.chat_models import ChatOpenAI

# get answer to question
def get_answer(question, user_id, save=True):
    # Prompt
    template = """
                Act as a AI assistant that read PDF and chat with user to explain PDF.
                Following Context is data of PDF that user want to know about information of.
                Use the following pieces of context to answer the question.
                if the context is empty, answer that you can't get any data from the pdf and OCR may be needed
                You can provide answer based on the context and try to answer as much as possible.
                Keep the answer as concise as possible, explain in detail, add a deep thought at the end.
                Give more weight to the context.
                If the user sends a greeting such as 'hi','hello' and 'good morning', don't make other answers, just send the user greeting and ask what you can help.
                If you can't find answer in pdf, don't make wrong answer and say that pdf don't have information of that question.
                Present the results as HTML.
                To help the user to understand your answer easily and make your answer looks clean, try to use form of a bullet list, ordered list, table, break lines.
                Make topics, titles, and main words and sentences presented in bold or italic
                Don't begin your answer with new line.

                
                Context:{context}

                
                Question: {question}


                Helpful Answer:"""
    prompt = PromptTemplate(input_variables=["query", "context"], template=template)

    new_chat = {}
    new_chat['question'] = question
    new_chat['sent'] = datetime.datetime.now().isoformat()

    db = Chroma(persist_directory=persist_directory, embedding_function=OpenAIEmbeddings(openai_api_key=OPENAI_API_KEY))
    llm = ChatOpenAI(openai_api_key=OPENAI_API_KEY, model_name='gpt-3.5-turbo')
    memory = ConversationBufferWindowMemory(memory_key='chat_history', return_messages=True)
    chat_history_path = os.path.join(settings.MEDIA_ROOT, str(user_id), 'history.json')
    chats = []
    if os.path.exists(chat_history_path) and save:
        with open(chat_history_path) as json_file:
        # Read the JSON data from the file
            chats = json.load(json_file)
            for chat in chats:
                memory.chat_memory.add_user_message(chat['question'])
                memory.chat_memory.add_ai_message(chat['answer'])
    db = None
    try:
        db = Chroma(persist_directory=persist_directory, embedding_function=OpenAIEmbeddings(openai_api_key=OPENAI_API_KEY))
        qa = ConversationalRetrievalChain.from_llm(llm, retriever=db.as_retriever(), memory = memory)
    except:
        qa = ConversationalRetrievalChain.from_llm(llm, memory = memory)
    qa.combine_docs_chain.llm_chain.prompt = prompt
    # langchain
    try: 
        response: str = qa.run(question)
    except:
        response = ' '
    # response = "This is a answer"
    response = response.replace("\n", "<br>")
    while response.startswith('<br>'):
        response = response.lstrip('<br>')
    response = replace_markdown_bold_with_html(response)
    new_chat['answer'] = response
    new_chat['received'] = datetime.datetime.now().isoformat()
    chats.append(new_chat)
    if save: 
        with open(chat_history_path, 'w') as json_file:
            # Write the data to the JSON file
            json.dump(chats, json_file)
    return response



import platform
from tempfile import TemporaryDirectory
from pathlib import Path

import pytesseract
from pdf2image import convert_from_path
from PIL import Image


def get_ocr_text(pdf_path):
    # Get the directory of the PDF file
    pdf_directory = os.path.dirname(pdf_path)
    # Get the filename without extension
    pdf_filename = os.path.splitext(os.path.basename(pdf_path))[0]
    # Create the text file path by joining the directory, filename, and ".txt" extension
    text_file_path = os.path.join(pdf_directory, pdf_filename + ".txt")

    if platform.system() == "Windows":
        # We may need to do some additional downloading and setup...
        # Windows needs a PyTesseract Download
        # https://github.com/UB-Mannheim/tesseract/wiki/Downloading-Tesseract-OCR-Engine

        pytesseract.pytesseract.tesseract_cmd = (
            r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        )
 
    # Path of the Input pdf
    PDF_file = pdf_path

    # Store all the pages of the PDF in a variable
    image_file_list = []

    text_file = text_file_path
    ''' Main execution point of the program'''
    with TemporaryDirectory() as tempdir:
        # Create a temporary directory to hold our temporary images.

        """
        Part #1 : Converting PDF to images
        """

        pdf_pages = convert_from_path(PDF_file, 500)
        # Read in the PDF file at 500 DPI

        # Iterate through all the pages stored above
        for page_enumeration, page in enumerate(pdf_pages, start=1):
            # enumerate() "counts" the pages for us.

            # Create a file name to store the image
            filename = f"{tempdir}\page_{page_enumeration:03}.jpg"

            # Declaring filename for each page of PDF as JPG
            # For each page, filename will be:
            # PDF page 1 -> page_001.jpg
            # PDF page 2 -> page_002.jpg
            # PDF page 3 -> page_003.jpg
            # ....
            # PDF page n -> page_00n.jpg

            # Save the image of the page in system
            page.save(filename, "JPEG")
            image_file_list.append(filename)

        """
        Part #2 - Recognizing text from the images using OCR
        """

        with open(text_file, "a") as output_file:
            # Open the file in append mode so that
            # All contents of all images are added to the same file

            # Iterate from 1 to total number of pages
            for image_file in image_file_list:

                # Set filename to recognize text from
                # Again, these files will be:
                # page_1.jpg
                # page_2.jpg
                # ....
                # page_n.jpg

                # Recognize the text as string in image using pytesserct
                text = str(((pytesseract.image_to_string(Image.open(image_file)))))

                # The recognized text is stored in variable text
                # Any string processing may be applied on text
                # Here, basic formatting has been done:
                # In many PDFs, at line ending, if a word can't
                # be written fully, a 'hyphen' is added.
                # The rest of the word is written in the next line
                # Eg: This is a sample text this word here GeeksF-
                # orGeeks is half on first line, remaining on next.
                # To remove this, we replace every '-\n' to ''.
                text = text.replace("-\n", "")

                # Finally, write the processed text to the file.
                output_file.write(text)

            # At the end of the with .. output_file block
            # the file is closed after writing all the text.
        # At the end of the with .. tempdir block, the 
        # TemporaryDirectory() we're using gets removed!     
    
    return text_file
    # End of main function!

