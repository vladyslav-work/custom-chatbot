import os
from dotenv import load_dotenv
from langchain.document_loaders import PyMuPDFLoader, DirectoryLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings.openai import OpenAIEmbeddings
from langchain.vectorstores.pinecone import Pinecone
import pinecone

load_dotenv()

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
PINECONE_API_KEY = os.getenv('PINECONE_API_KEY')
PINECONE_API_ENV = os.getenv('PINECONE_API_ENV')
PINECONE_INDEX_NAME = os.getenv('PINECONE_INDEX_NAME')

pinecone.init(api_key=PINECONE_API_KEY, environment=PINECONE_API_ENV)

# Create chromdb for each document when uploading
def read():
    temp_path = "/home/ubuntu/custom-chatbot/media/temp"
    
    # text_loader_kwargs={'autodetect_encoding': True}
    # loader = DirectoryLoader(temp_path, glob='**/*.pdf', silent_errors=True, show_progress=True, use_multithreading=True, loader_cls=TextLoader, loader_kwargs=text_loader_kwargs)
    embeddings = OpenAIEmbeddings(openai_api_key=OPENAI_API_KEY, show_progress_bar=True)
    vs = Pinecone.from_existing_index(
            index_name=PINECONE_INDEX_NAME, 
            embedding=embeddings,
            namespace='rtb'
        )
    text_loader_kwargs={'autodetect_encoding': True}
    loader = DirectoryLoader(temp_path, glob='**/*.txt', silent_errors=True, show_progress=True, use_multithreading=True, loader_cls=TextLoader, loader_kwargs=text_loader_kwargs)
    documents = loader.load()
    text_splitter = RecursiveCharacterTextSplitter(['\n\n', '\n', ' '], chunk_size=400, chunk_overlap=20)
    docs = text_splitter.split_documents(documents)
    vs.add_documents(docs)    

value = read()
print('trained ====================> ', value)

os.system('pm2 stop pinecone-text')
