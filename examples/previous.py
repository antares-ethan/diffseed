"""page_count accepts item_count >= 0 and page_size > 0. Other fields are optional."""
def page_count(query):
    count, size = query["item_count"],query["page_size"]
    return {"pages": max(1,(count + size - 1)//size)}
