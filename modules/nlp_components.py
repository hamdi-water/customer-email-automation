# modules/nlp_components.py
import spacy
from spacy.language import Language
from spacy.tokens import Doc
from spacy.util import filter_spans

@Language.component("merge_hyphens_punct")
def merge_hyphens_punct(doc: Doc) -> Doc:
    spans = []
    for tok in doc:
        if "-" in tok.text and tok.text.replace("-", "").isalnum():
            spans.append(doc[tok.i:tok.i+1])
        if tok.is_punct and tok.i > 0 and not doc[tok.i-1].is_punct:
            spans.append(doc[tok.i-1:tok.i+1])
    spans = filter_spans(spans)
    with doc.retokenize() as ret:
        for span in spans:
            ret.merge(span)
    return doc
