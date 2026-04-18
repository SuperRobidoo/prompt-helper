from prompt_helper.prompt import Prompt, QAPair


def test_initial_state():
    p = Prompt(description="Write a blog post")
    assert p.description == "Write a blog post"
    assert p.draft == ""
    assert p.qa_history == []
    assert p.final == ""
    assert not p.has_final()


def test_add_qa():
    p = Prompt(description="test")
    p.add_qa("What tone?", "Casual")
    assert len(p.qa_history) == 1
    assert p.qa_history[0].question == "What tone?"
    assert p.qa_history[0].answer == "Casual"


def test_add_multiple_qa():
    p = Prompt(description="test")
    p.add_qa("Q1", "A1")
    p.add_qa("Q2", "A2")
    assert len(p.qa_history) == 2
    assert isinstance(p.qa_history[0], QAPair)


def test_has_final_true():
    p = Prompt(description="test")
    p.final = "Final prompt text"
    assert p.has_final()


def test_has_final_false():
    p = Prompt(description="test")
    assert not p.has_final()
