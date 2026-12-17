"""Index short Markdown sections with Persian-aware lexical retrieval."""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

TRANSLATION = str.maketrans("يىك٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹‌", "ییک01234567890123456789 ")
STOP_WORDS = set(
    "آیا از به با و یا برای را در یک این آن که هم من ما چی چیست چه چطور "
    "میشه میشه می شه میخوام قیمتش دارم لطفا است هست هس هستش هستند رو تون تونم "
    "چطوری مورد درباره چیه دارید میخواستم کنم میخوام کنم آنقدر".split()
)


def terms(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold().translate(TRANSLATION)
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    return [word for word in re.findall(r"[^\W_]+", normalized) if word not in STOP_WORDS]


@dataclass(frozen=True)
class Section:
    ref: str
    heading: str
    text: str


def load_sections(directory: Path) -> list[Section]:
    sections = []
    for document in sorted(directory.glob("*.md")):
        blocks = re.split(r"(?m)^##[ \t]+", document.read_text(encoding="utf-8"))
        for position, block in enumerate(blocks[1:], 1):
            heading, _, body = block.partition("\n")
            if heading.strip() and body.strip():
                sections.append(Section(f"{document.stem}#{position}", heading.strip(), body.strip()))
    if not sections:
        raise ValueError(f"No Markdown sections found in {directory}")
    return sections


class KnowledgeIndex:
    def __init__(self, sections: list[Section]):
        self.sections = sections
        self.section_terms = [Counter(terms(f"{item.heading} {item.text}")) for item in sections]
        self.document_frequency = Counter(word for counts in self.section_terms for word in counts)

    def search(self, question: str, limit: int = 3) -> list[Section]:
        query = set(terms(question))
        if not query:
            return []
        ranked = []
        for section, counts in zip(self.sections, self.section_terms, strict=True):
            matches = query & counts.keys()
            if len(matches) < min(2, len(query)) or len(matches) / len(query) < 0.6:
                continue
            score = sum(
                (1 + math.log(counts[word]))
                * math.log(1 + len(self.sections) / self.document_frequency[word])
                for word in sorted(matches)
            )
            ranked.append((score, section))
        ranked.sort(key=lambda match: (-match[0], match[1].ref))
        return [section for _, section in ranked[:limit]]
