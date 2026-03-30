import os
import asyncio
from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions
from dotenv import load_dotenv
from pathlib import Path
import PyPDF2
import re


load_dotenv()


class RAGKnowledgeBase:

    def __init__(self):
        self.documents = []
        self.metadata = []
        print("Created knowledge base")

    def add_document(self, text: str, doc_name: str):
        chunks = self._chunk_text(text)
        for i, chunk in enumerate(chunks):
            self.documents.append(chunk)
            self.metadata.append({"source": doc_name, "chunk_index": i})
        print(f" {doc_name} ({len(chunks)} chunks)")

    def _chunk_text(self, text: str, chunk_size: int = 500):
        words = text.split()
        chunks = []
        for i in range(0, len(words), chunk_size):
            chunk = " ".join(words[i : i + chunk_size])
            chunks.append(chunk)
        return chunks

    def retrieve(self, query_text: str, top_k: int = 3):
        if len(self.documents) == 0:
            return []

        query_keywords = self._extract_keywords(query_text)

        scores = []
        for doc in self.documents:
            doc_lower = doc.lower()
            score = sum(1 for keyword in query_keywords if keyword in doc_lower)
            scores.append(score)

        indexed_scores = [(i, score) for i, score in enumerate(scores)]
        indexed_scores.sort(key=lambda x: x[1], reverse=True)
        top_indices = [idx for idx, score in indexed_scores[:top_k] if score > 0]

        retrieved_chunks = []
        for idx in top_indices:
            retrieved_chunks.append(
                {"text": self.documents[idx], "source": self.metadata[idx]["source"]}
            )
        return retrieved_chunks

    def _extract_keywords(self, text: str):
        words = re.findall(r"\b\w+\b", text.lower())
        return words

    def count(self):
        return len(self.documents)

    def get_sources(self):
        return list(set([m["source"] for m in self.metadata]))


def load_text_file(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


def load_pdf_file(file_path: str) -> str:
    text = ""
    with open(file_path, "rb") as f:
        pdf_reader = PyPDF2.PdfReader(f)
        for page in pdf_reader.pages:
            text += page.extract_text()
    return text


async def research_agent(user_goal: str, rag_kb: RAGKnowledgeBase) -> str:
    print("\n" + "=" * 70)
    print("RESEARCH AGENT - Starting Analysis")
    print("\n" + "=" * 70)
    print(f"\nAnalyzing request: {user_goal}\n")

    print("Searching knowledge base...\n")
    retrieved_chunks = rag_kb.retrieve(user_goal, top_k=5)

    if retrieved_chunks:
        context = "\n\n---\n\n".join(
            [f"From {chunk['source']}:\n{chunk['text']}" for chunk in retrieved_chunks]
        )
        print(f"Found {len(retrieved_chunks)} relevant document sections\n")
    else:
        context = "No specific documentation found."
        print("No relevant documentation found\n")

    research_prompt = f"""You are a Research Agent. Analyze the user's request and create a CONCISE specification.

    USER REQUEST:
    {user_goal}

    DOCUMENTATION:
    {context}

    CREATE A SPECIFICATION WITH:

    1. WHAT TO BUILD (2-3 sentences)
    - Core functionality needed
    - Key features

    2. FILES TO CREATE (List 3-5 essential files)
    - File name and purpose
    - What goes in each file

    3. IMPLEMENTATION GUIDELINES (3-5 bullet points)
    - Key best practices from doc
    - Important considerations
    - Technologies to use

    KEEP IT SIMPLE AND FOCUSED. The implementation agent will create 3-5 files based on your spec.
    Be specific but concise. Reference the documentation when relevant.
"""

    research_options = ClaudeAgentOptions(
        system_prompt="You are a Research Agent. Create CONCISE, ACTIONABLE specifications. Focus on essentials. Keep specs short and focused (under 200 words). Output only the specification with the required sections — no extra commentary.",
        allowed_tools=["Read", "Grep"],
        permission_mode="default",
        model=os.getenv("MODEL"),
    )

    print("Research Agent working...\n")
    print("-" * 70 + "\n")

    specification = ""

    async with ClaudeSDKClient(options=research_options) as client:
        await client.query(research_prompt)

        async for message in client.receive_response():
            if hasattr(message, "content"):
                if isinstance(message.content, list):
                    for block in message.content:
                        if hasattr(block, "text"):
                            specification += block.text
                            print(block.text)
                elif isinstance(message.content, str):
                    specification += message.content
                    print(message.content)
    print("\n" + "-" * 70)
    print("\nResearch Agent completed specification\n")
    print("=" * 70)

    return specification


async def implementation_agent(specification: str, user_goal: str) -> None:
    print("\n" + "=" * 70)
    print("IMPLEMENTATION AGENT - Starting Build")

    implementation_prompt = f"""You are an Implementation Agent. Build a solution based on this specification.

    SPECIFICATION FROM RESEARCH AGENT:
    {specification}

    CRITICAL RULES:
    1. Create files in the CURRENT DIRECTORY (workspace folder)
    2. Use the Write tool to actually create each file
    3. Create files ONE AT A TIME
    4. Keep implementation SIMPLE and PRACTICAL
    5. Don't create too many files - focus on essentials
    6. Use RELATIVE PATHS like: Button.jsx, LoginForm.jsx, styles.css

    WORKFLOW:
    1. Analyze the spec and decide what files to create
    2. Create each file using Write tool
    3. Verify each file was created successfully
    4. Summarize what you build

    IMPORTANT: Don't try to create a huge project. Create 3-5 essential files that demonstrate the concept.

    Start implementing now! Use the Write tool for each file.
"""

    implementation_options = ClaudeAgentOptions(
        system_prompt="""You are an Implementation Agent specializing in building solutions.
        
        CRITICAL INSTRUCTIONS:
        - You must use the Write tool to create files
        - Create files in the CURRENT WORKING DIRECTORY
        - Use RELATIVE file paths (e.g., "LoginForm.jsx", "Button.jsx")
        - Create files ONE AT A TIME
        - Keep implementations simple and focused
        - After creating a file, verify it exists using Read tool

        Your job is to BUILD, not just plan. Use tools to create actual files.""",
        allowed_tools=["Write", "Read", "Glob"],
        permission_mode="acceptEdits",
        cwd="./workspace",
        model=os.getenv("MODEL"),
    )

    print("Implementation Agent working...\n")
    print("-" * 70 + "\n")

    files_created = []

    async with ClaudeSDKClient(options=implementation_options) as client:
        await client.query(implementation_prompt)

        async for message in client.receive_response():
            if hasattr(message, "content"):
                if isinstance(message.content, list):
                    for block in message.content:
                        if hasattr(block, "text"):
                            print(block.text)
                        elif hasattr(block, "name"):

                            tool_name = block.name
                            if tool_name == "Write" and hasattr(block, "input"):
                                file_path = block.input.get("file_path", "unknown")
                                files_created.append(file_path)
                                print(f"\nCreated: {file_path}")
                            elif tool_name == "Read" and hasattr(block, "input"):
                                file_path = block.input.get("file_path", "unknown")
                                print(f"Verified: {file_path}")

    print("\n" + "-" * 70)
    print(f"\nImplementation Agent created {len(files_created)} file(s)")
    if files_created:
        print("\nFiles created:")
        for file in files_created:
            print(f"    - {file}")
    print("\n" + "-" * 70)


async def two_agent_workflow(user_goal: str, rag_kb: RAGKnowledgeBase):
    print("\n" + "=" * 70)
    print("TWO-AGENT WORKFLOW STARTING")
    print("\n" + "=" * 70)
    print(f"\nUser Goal: {user_goal}\n")
    print("Workflow: Research -> Specification -> Implementation Agent\n")
    print("=" * 70)

    specification = await research_agent(user_goal, rag_kb)

    await implementation_agent(specification, user_goal)

    print("\n" + "=" * 70)
    print("TWO-AGENT WORKFLOW COMPLETE")
    print("\n" + "=" * 70)


def load_documents(rag_kb: RAGKnowledgeBase, docs_folder: Path) -> int:
    files_loaded = 0

    for file_path in sorted(docs_folder.glob("*")):
        if file_path.suffix.lower() in [
            ".txt",
            ".pdf",
        ]:
            try:
                doc_name = file_path.name
                if file_path.suffix.lower() == ".txt":
                    content = load_text_file(str(file_path))
                elif file_path.suffix.lower() == ".pdf":
                    content = load_pdf_file(str(file_path))
                rag_kb.add_document(content, doc_name)
                files_loaded += 1
            except Exception as e:
                print(f"Error loading {file_path.name}: {e}")

    if files_loaded > 0:
        print(f"\nLoaded {files_loaded} document(s)\n")

    return files_loaded


async def main():
    """
    Main function - Two-Agent Workflow Demo
    """

    print("\n" + "=" * 70)
    print("TWO-AGENT WORKFLOW SYSTEM")
    print("\t(Research Agent + Implementation Agent)")
    print("=" * 70)
    print(
        """
    Commands:
          - Type your goal for two-agent execution
          - 'workspace' - Show created files
          - 'quit' - Exit
"""
    )
    print("=" * 70)

    workspace = Path("./workspace")
    workspace.mkdir(exist_ok=True)
    print(f"\nWorkspace: {workspace.absolute()}\n")

    rag_kb = RAGKnowledgeBase()
    docs_folder = Path("./docs")
    load_documents(rag_kb, docs_folder)

    print("=" * 70)

    while True:
        print("\nEnter your goal")
        user_input = input("--> ").strip()

        if user_input.lower() in ["quit", "exit", "q"]:
            print("\nGoodbye!\n")
            break
        elif user_input.lower() == "workspace":
            print(f"\nWorkspace: {workspace.absolute()}")
            files = list(workspace.rglob("*"))
            if files:
                print("Files created:")
                for file in sorted(files):
                    if file.is_file():
                        rel_path = file.relative_to(workspace)
                        print(f" - {rel_path}")
            else:
                print("     (empty)")
        elif not user_input:
            print("Please enter a goal!")
            continue
        else:
            await two_agent_workflow(user_input, rag_kb)
            print(f"\nCheck workspace folder: {workspace.absolute()}")


if __name__ == "__main__":
    asyncio.run(main())
