from langchain_community.document_loaders import WebBaseLoader
from langchain.chains.summarize import load_summarize_chain
from langchain_core.prompts import PromptTemplate
from utils.llm_utils import chatmodel
from langchain.chains.combine_documents.stuff import StuffDocumentsChain
from langchain.chains.llm import LLMChain
from langchain.chains.combine_documents.reduce import ReduceDocumentsChain
from langchain.chains.combine_documents.map_reduce import MapReduceDocumentsChain
from langchain.text_splitter import CharacterTextSplitter

# 实现文本摘要三种方式
'''
1.stuff填充
2.map-reduce映射-规约
3.refine细化
'''
loader = WebBaseLoader('https://lilianweng.github.io/posts/2023-06-23-agent/')
doc = loader.load()

# 写法一
# chain = load_summarize_chain(llm=chatmodel, chain_type="stuff", verbose=True)
# result = chain.invoke(doc, return_only_outputs=True)
# print(result['output_text'])

# 写法二

# prompt_template = """
#     针对下面的内容，写一个间接的总结摘要："{text}" 简洁的总结摘要:
# """
# prompt = PromptTemplate.from_template(prompt_template)
# llm_chain = LLMChain(llm=chatmodel, prompt=prompt)
#
# stuff_chain = StuffDocumentsChain(
#     llm_chain=llm_chain,
#     document_variable_name="text",
#     verbose=True
# )
#
# result = stuff_chain.invoke(doc, return_only_outputs=True)
# print(result['output_text'])

# map-reduce
# 第一步切割
text_splite = CharacterTextSplitter.from_tiktoken_encoder(chunk_size=1000,
                                                          chunk_overlap=0)  # 表示每一份允许重复的数量chunk_overlap为0
splite_doc = text_splite.split_documents(doc)
map_template = """
以下是一组文档
"{docs}"
根据这个文档列表，请给出总结摘要。
"""
prompt_map = PromptTemplate.from_template(map_template)
map_chain = LLMChain(llm=chatmodel, prompt=prompt_map)

reduce_template = """
以下是一组总结摘要
"{docs}"
将这些内容提炼成一个最终的、统一的总结摘要。
"""
prompt_reduce = PromptTemplate.from_template(reduce_template)
reduce_chain = LLMChain(llm=chatmodel, prompt=prompt_reduce)

'''
如果map之后文档的积累token数超过了4000个，那么我们将递归的将文档以<=4000个token的批次传递给我们Stuff
一旦这些批量摘要的积累大小小于4000个token，我们将它们全部传递给StuffDocumentChain最后一次
'''
combine_chain = StuffDocumentsChain(
    llm_chain=reduce_chain,
    document_variable_name="docs",
    verbose=True
)

reduce_chain_new = ReduceDocumentsChain(
    combine_documents_chain=combine_chain,  # 最终调用chain
    collapse_documents_chain=combine_chain,  # 中间汇总chain
    token_max=4000,
    input_key="docs",
    output_key="output_text",
    verbose=True
)

map_reduce_chain = MapReduceDocumentsChain(
    llm_chain=map_chain,
    reduce_documents_chain=reduce_chain_new,
    document_variable_name="docs",
    output_key="output_text",
    verbose=True,
    return_intermediate_steps=False
)

# 调用最终的chain
result = map_reduce_chain.invoke(splite_doc)
print(result['output_text'])

# 第三种方式refine
# refine_chain = load_summarize_chain(llm=chatmodel, chain_type="refine", verbose=True)
# result = refine_chain.invoke(splite_doc, return_only_outputs=True)
# print(result['output_text'])
