import os

OPENAI_API_KEY = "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"

persist_directory = "/home/ubuntu/custom-chatbot/media/chromadb"


from langchain.vectorstores import Chroma
from langchain.document_loaders import PyMuPDFLoader, TextLoader, DirectoryLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings.openai import OpenAIEmbeddings

def delete_folder_contents(folder_path):
    for root, dirs, files in os.walk(folder_path):
        # Delete all files
        for file in files:
            file_path = os.path.join(root, file)
            os.remove(file_path)

        # Delete all subdirectories
        for dir in dirs:
            dir_path = os.path.join(root, dir)
            os.rmdir(dir_path)

import json
import numpy as np
# Create chromdb for each document when uploading
def read():
    db_path = os.path.join(persist_directory, 'chroma.sqlite3')
    temp_path = "/home/ubuntu/custom-chatbot/media/temp"
    if not os.path.exists(persist_directory):
        os.makedirs(persist_directory)
    if not os.path.exists(temp_path):
        os.makedirs(temp_path)
    # text_loader_kwargs={'autodetect_encoding': True}
    # loader = DirectoryLoader(temp_path, glob='**/*.pdf', silent_errors=True, show_progress=True, use_multithreading=True, loader_cls=TextLoader, loader_kwargs=text_loader_kwargs)
    loader = DirectoryLoader(temp_path, glob='**/*.pdf', silent_errors=True, show_progress=True, use_multithreading=True, loader_cls=PyMuPDFLoader)
    documents = loader.load()
    text_splitter = RecursiveCharacterTextSplitter(['\n\n', '\n', ' '], chunk_size=400, chunk_overlap=20)
    embeddings = OpenAIEmbeddings(openai_api_key=OPENAI_API_KEY, show_progress_bar=True)
    docs = text_splitter.split_documents(documents)
    json_data = json.dumps(docs)
    split_json = np.array_split(json_data, 350)
    split_parts = [json.loads(part) for part in split_json]
    for each_docs in split_parts:
        if os.path.exists(db_path):
            # The file exists in the specified folder
            print('docs 1====================>', len(each_docs))
            db = Chroma(persist_directory=persist_directory, embedding_function=embeddings)
            texts = [doc.page_content for doc in each_docs]
            metadatas = [doc.metadata for doc in each_docs]
            db.add_texts(texts=texts, metadatas=metadatas)
            db.persist()
            # delete_folder_contents(temp_path)
            return True
        else:
            # The file does not exist in the specified folder
            print('docs 0====================>', len(each_docs))
            db = Chroma.from_documents(docs, embeddings, persist_directory=persist_directory)
            db.persist()
        
            return False
    

value = read()
print('trained ====================> ', value)

os.system('pm2 stop train')

