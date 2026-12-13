"""page_count accepts item_count >= 0 and page_size > 0. Other fields are optional."""
def page_count(query):
    return {"pages": 1+query["item_count"]//query["page_size"]}
