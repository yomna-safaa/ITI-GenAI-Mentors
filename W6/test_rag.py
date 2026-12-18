import unittest
from unittest.mock import patch

from rag import RetrievedChunk, format_context, split_text


class SplitTextTests(unittest.TestCase):
    def test_chunks_are_bounded_and_overlap(self) -> None:
        text = " ".join(f"word{i}" for i in range(40))
        chunks = split_text(text, chunk_size=50, overlap=10)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 50 for chunk in chunks))
        self.assertTrue(any(
            set(left.split()) & set(right.split())
            for left, right in zip(chunks, chunks[1:])
        ))

    def test_rejects_invalid_overlap(self) -> None:
        with self.assertRaises(ValueError):
            split_text("some text", chunk_size=10, overlap=10)


class ContextTests(unittest.TestCase):
    def test_context_labels_sources_and_sections(self) -> None:
        context = format_context(
            [
                RetrievedChunk(
                    text="Students must complete the required credits.",
                    source="Page 4",
                    section="Graduation requirements",
                    distance=0.12,
                )
            ]
        )

        self.assertIn("[S1] Page 4 — Graduation requirements", context)
        self.assertIn("Students must complete the required credits.", context)


class LocalGenerationTests(unittest.TestCase):
    def test_decodes_only_generated_answer_tokens(self) -> None:
        import torch

        from rag import generate_answer

        class FakeTokenizer:
            eos_token_id = 0

            def apply_chat_template(self, messages, **kwargs):
                self.messages = messages
                return {"input_ids": torch.tensor([[1, 2]])}

            def decode(self, tokens, skip_special_tokens):
                self.decoded_tokens = tokens.tolist()
                return "Students need 75% attendance. [S1]"

        class FakeModel:
            def generate(self, input_ids, **kwargs):
                return torch.tensor([[1, 2, 3]])

        tokenizer = FakeTokenizer()
        model = FakeModel()
        chunk = RetrievedChunk(
            text="Students must attend 75 percent of lectures.",
            source="Page 4",
            section="Attendance",
            distance=0.1,
        )

        with patch("torch.inference_mode"):
            answer = generate_answer(
                "What attendance is required?",
                [chunk],
                tokenizer,
                model,
                "cpu",
            )

        self.assertEqual(answer, "Students need 75% attendance. [S1]")
        self.assertEqual(tokenizer.decoded_tokens, [3])
        self.assertIn("[S1]", tokenizer.messages[1]["content"])


if __name__ == "__main__":
    unittest.main()
