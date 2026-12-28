import tomllib
from pathlib import Path
from datetime import datetime

from together import Together

from .prompts import TESTING

project_root = Path(__file__).resolve().parents[2]
SAVE_PATH = project_root / "reports"

settings_path = project_root / "config.toml"

if not settings_path.exists():
    settings_path = project_root / "config.example.toml"

with settings_path.open("rb") as f:
    config = tomllib.load(f)


def get_answer(
    system: str, user_p: str, model: str, record_thinking: bool = True
) -> Path:
    save_path = SAVE_PATH
    client = Together()  # reads TOGETHER_API_KEY from environment

    thinking_record_string: str = ""
    answer_record_string: str = ""

    stream = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user_p},
        ],
        stream=True,
        reasoning_effort=config["modelparams"]["reasoning_effort"],
    )

    printed_answer_header = False

    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta

        # Reasoning models return their thinking in `reasoning_content` or
        # `reasoning`, depending on the model.
        thinking = getattr(delta, "reasoning_content", None) or getattr(
            delta, "reasoning", None
        )
        if thinking:
            print(thinking, end="", flush=True)
            thinking_record_string += thinking

        # The final answer arrives in `content`.
        if getattr(delta, "content", None):
            if not printed_answer_header:
                print("\n\n--- Answer ---\n", flush=True)
                printed_answer_header = True
            print(delta.content, end="", flush=True)
            answer_record_string += delta.content

    THINK: str = "\n" + "=" * 10 + "THINKING TRACE" + "=" * 10 + "\n\n"
    ANSWER: str = "\n\n" + "=" * 10 + "ANSWER" + "=" * 10 + "\n\n"

    if record_thinking:
        record_string: str = (
            THINK + thinking_record_string + ANSWER + answer_record_string
        )
    else:
        record_string: str = ANSWER + answer_record_string

    _save(record_string, save_path, model_name=model)

    return save_path


def _save(report: str, path: Path, model_name: str, test: bool = False) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d___%H_%M_%S")
    actual_mod = model_name.split("/")[-1]
    folder = path / actual_mod
    folder.mkdir(parents=True, exist_ok=True)
    if test:
        file = folder / f"TEST_{timestamp}.md"
    else:
        file = folder / f"{timestamp}.md"
    file.write_text(report, encoding="utf-8")


def test_answer(
    prompt: str,
    report_name: str,
    save_path: Path,
    model: str,
    record_thinking: bool = True,
):
    client = Together()

    report = (save_path / model.split("/")[-1] / report_name).read_text()

    prompt = prompt.format(report=report)

    print(f"\n\n****THIS IS THE TESTER*****\n\n{prompt}\n\n")
    thinking_record_string: str = ""
    answer_record_string: str = ""

    printed_answer_header = False

    stream = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "user", "content": prompt},
        ],
        stream=True,
        reasoning_effort="none",
    )

    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta

        # Reasoning models return their thinking in `reasoning_content` or
        # `reasoning`, depending on the model.
        thinking = getattr(delta, "reasoning_content", None) or getattr(
            delta, "reasoning", None
        )
        if thinking:
            print(thinking, end="", flush=True)
            thinking_record_string += thinking

        # The final answer arrives in `content`.
        if getattr(delta, "content", None):
            if not printed_answer_header:
                print("\n\n--- Answer ---\n", flush=True)
                printed_answer_header = True
            print(delta.content, end="", flush=True)
            answer_record_string += delta.content

    THINK: str = "\n" + "=" * 10 + "THINKING TRACE" + "=" * 10 + "\n\n"
    ANSWER: str = "\n\n" + "=" * 10 + "ANSWER" + "=" * 10 + "\n\n"

    if record_thinking:
        record_string: str = (
            THINK + thinking_record_string + ANSWER + answer_record_string
        )
    else:
        record_string: str = ANSWER + answer_record_string

    _save(record_string, save_path, model_name=model, test=True)
