from dataclasses import dataclass, field


@dataclass
class QAPair:
    question: str
    answer: str


@dataclass
class Prompt:
    description: str
    draft: str = ""
    qa_history: list[QAPair] = field(default_factory=list)
    final: str = ""

    def add_qa(self, question: str, answer: str) -> None:
        self.qa_history.append(QAPair(question=question, answer=answer))

    def has_final(self) -> bool:
        return bool(self.final)
