import os, glob
import fitz
from elasticsearch import Elasticsearch

es = Elasticsearch(
    ['https://localhost:9200'],
    http_auth=('elastic', 'lOYu8=DcL0XSj1xi5uBi'),
    use_ssl=True,
    verify_certs=True,
    ca_certs='/home/ubuntu/elasticsearch-8.11.3/config/certs/http_ca.crt'
    )

def index_pdf_files(directory):
    for filename in os.listdir(directory):
        if filename.endswith('.pdf'):
            filepath = os.path.join(directory, filename)
            with fitz.open(filepath) as doc:
                content = ""
                # Iterate over each page
                for page in doc:
                    content += page.get_text()
                
                # Indexing the content in Elasticsearch
                es.index(index='decisions', document={
                    'filepath': filepath,
                    'filename': filename,
                    'content': content,
                })

temp_path = "/home/ubuntu/custom-chatbot/media/temp"
directories = []
for root, dirs, _ in os.walk(temp_path):
    # Delete all files
    for dir in dirs:
        dir_path = os.path.join(root, dir)
        pdf_files = glob.glob(os.path.join(dir_path, "*.pdf"))
        if pdf_files and len(pdf_files): directories.append(dir_path)

count = 0
for dir in directories:
    print(f'=== {count} / {len(directories) } === "{dir}" ')
    index_pdf_files(dir)
    count += 1

print('++==========+++++======== complete +++++++++++----------')

os.system('pm2 stop elastic')
