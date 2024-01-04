from elasticsearch import Elasticsearch

es = Elasticsearch(
    ['https://localhost:9200'],
    http_auth=('elastic', 'lOYu8=DcL0XSj1xi5uBi'),
    verify_certs=True,
    ca_certs='/home/ubuntu/elasticsearch-8.11.3/config/certs/http_ca.crt'
    )

def search(query : str) -> str:
    response = es.search(index='decisions', query={"multi_match": {"query": query, "fields":["filename", "content"]}}, size=5)
    print([decision['_source']['filename'] for decision in response['hits']['hits']])
    return response['hits']['hits']


search('5 decisions that landlord won in dispute resolution in october, 2023.')