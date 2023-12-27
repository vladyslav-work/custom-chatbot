import os, glob
from dotenv import load_dotenv
from langchain.vectorstores import Chroma
from langchain.document_loaders import PyMuPDFLoader, DirectoryLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings.openai import OpenAIEmbeddings
from langchain.docstore.document import Document
from langchain.vectorstores.pinecone import Pinecone
import pinecone

load_dotenv()

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
PINECONE_API_KEY = os.getenv('PINECONE_API_KEY')
PINECONE_API_ENV = os.getenv('PINECONE_API_ENV')
PINECONE_INDEX_NAME = os.getenv('PINECONE_INDEX_NAME')
pinecone.init(api_key=PINECONE_API_KEY, environment=PINECONE_API_ENV)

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

# Create chromdb for each document when uploading
def read():
    temp_path = "/home/ubuntu/custom-chatbot/media/temp"
    if not os.path.exists(temp_path):
        os.makedirs(temp_path)
    directories = []
    for root, dirs, _ in os.walk(temp_path):
        # Delete all files
        for dir in dirs:
            dir_path = os.path.join(root, dir)
            pdf_files = glob.glob(os.path.join(dir_path, "*.pdf"))
            if pdf_files and len(pdf_files): directories.append(dir_path)
    
    # text_loader_kwargs={'autodetect_encoding': True}
    # loader = DirectoryLoader(temp_path, glob='**/*.pdf', silent_errors=True, show_progress=True, use_multithreading=True, loader_cls=TextLoader, loader_kwargs=text_loader_kwargs)
    count = 0
    embeddings = OpenAIEmbeddings(openai_api_key=OPENAI_API_KEY, show_progress_bar=True)
    vs = Pinecone.from_existing_index(
            index_name=PINECONE_INDEX_NAME, 
            embedding=embeddings
        )
    for dir in directories:
        print(f'=========== {count} of {len(directories)} ========== >')
        loader = DirectoryLoader(temp_path, glob='**/*.pdf', silent_errors=True, show_progress=True, use_multithreading=True, loader_cls=PyMuPDFLoader)
        documents = loader.load()
        text_splitter = RecursiveCharacterTextSplitter(['\n\n', '\n', ' '], chunk_size=400, chunk_overlap=20)
        docs = text_splitter.split_documents(documents)
        
        # Using list comprehension and slicing
        n = len(docs)
        split_size = n // 3
        parts = [docs[i:i+split_size] for i in range(0, n, split_size)]

        # Print the three parts
        for part in parts:
            print(part)
            vs.add_documents(part)

value = read()
print('trained ====================> ', value)

os.system('pm2 stop pinecone')


# def chat_gpt(vectorstore):
# 	qa = ConversationalRetrievalChain.from_llm(OpenAI(temperature=0), vectorstore.as_retriever(), return_source_documents=True)

# 	chat_history = []

# 	# In all matters related to cannabis, how maney cases do you have for consideration?
# 	query = "how maney cases do you have for consideration?"
# 	result = qa({"question": query, "chat_history": chat_history})
# 	print('\n Sources:')
# 	sources = result['source_documents'] 

# 	for source in sources:
# 		print(source.metadata)

# vectorstore = Pinecone.from_existing_index(
#             index_name=PINECONE_INDEX_NAME, 
#             embedding=embeddings,
#             namespace='decisions'
#         )









