import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ComponentProps } from "react";
import { ChatInput } from "@/components/chat/chat-input";
import { OutputSelector } from "@/components/chat/output-selector";
import { ValidationPanel } from "@/components/code-editor/validation-panel";
import { EmptyState } from "@/components/chat/empty-state";
import { ConversationItem } from "@/components/history/conversation-item";
import { useChatStore } from "@/store/chat-store";

vi.mock("next/dynamic", () => ({ default: () => (props: { value: string; onChange: (value: string) => void }) => <textarea aria-label="Code editor" value={props.value} onChange={(event) => props.onChange(event.target.value)} /> }));
vi.mock("@/services/execution-service", () => ({ executionService: {
  runPython: vi.fn(async () => ({ status: "success", stdout: "hello\n", stderr: "", error: null, exit_code: 0, execution_time_ms: 5 })),
  runSql: vi.fn(async () => ({ status: "success", columns: ["n"], rows: [[2]], row_count: 1, execution_time_ms: 4, truncated: false, error: null })),
  save: vi.fn(async (_conversation: string, _message: string, code: string) => ({ message_id: "m1", edited_code: code })),
  edit: vi.fn(async () => ({ status: "approved", code: "print('edited')\n", output_type: "python", message: "Approved", retry_count: 0 })),
} }));
import { CodeViewer } from "@/components/code-editor/code-viewer";
import { executionService } from "@/services/execution-service";

beforeEach(() => useChatStore.getState().select(null));
function renderCodeViewer(props: ComponentProps<typeof CodeViewer>) {
  return render(<QueryClientProvider client={new QueryClient()}><CodeViewer {...props} /></QueryClientProvider>);
}

test("no output type is preselected and choosing reports it", async () => {
  const change = vi.fn();
  render(<OutputSelector value={null} onChange={change} />);
  expect(screen.getAllByRole("radio").every((r) => !(r as HTMLInputElement).checked)).toBe(true);
  await userEvent.click(screen.getByLabelText("Python"));
  expect(change).toHaveBeenCalledWith("python");
});

test("an example prompt reports its intended output type", async () => {
  const choose = vi.fn();
  render(<EmptyState onSuggestion={choose} />);
  await userEvent.click(screen.getByRole("button", { name: /Generate a SQL query to retrieve monthly sales/ }));
  expect(choose).toHaveBeenCalledWith("Generate a SQL query to retrieve monthly sales.", "sql");
});

test("send requires a prompt and an explicit output type", async () => {
  const send = vi.fn();
  render(<ChatInput busy={false} onSend={send} />);
  expect(screen.getByRole("button", { name: /send/i })).toBeDisabled();
  await userEvent.type(screen.getByLabelText("Describe what you need"), "list employees");
  expect(screen.getByRole("button", { name: /send/i })).toBeDisabled();
  await userEvent.click(screen.getByLabelText("SQL"));
  await userEvent.click(screen.getByLabelText("Describe what you need"));
  await userEvent.keyboard("{Enter}");
  expect(send).toHaveBeenCalledOnce();
  expect(useChatStore.getState().outputType).toBe("sql");
});

test("validation failure shows backend messages", () => {
  render(<ValidationPanel validation={{ passed: false, errors: [{ code: "restricted_import", message: "Restricted import: os", line: 1 }], warnings: [], checks: [], note: "" }} />);
  expect(screen.getByText("Static validation failed")).toBeInTheDocument();
  expect(screen.getByText(/Restricted import: os/)).toBeInTheDocument();
});

test("rename saves and delete requires confirmation", async () => {
  const rename = vi.fn();
  const remove = vi.fn();
  render(<ul><ConversationItem active conversation={{ id: "1", title: "Old", status: "active", created_at: "", updated_at: "" }}
    onOpen={vi.fn()} onRename={rename} onDelete={remove} /></ul>);
  await userEvent.click(screen.getByLabelText("Rename Old"));
  await userEvent.clear(screen.getByLabelText("Conversation title"));
  await userEvent.type(screen.getByLabelText("Conversation title"), "New{Enter}");
  expect(rename).toHaveBeenCalledWith("New");
  await userEvent.click(screen.getByLabelText("Delete Old"));
  expect(remove).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(remove).toHaveBeenCalledOnce();
});

test("editable Python runs, shows output, clears output, and restores the original", async () => {
  renderCodeViewer({ code: "print('original')", language: "python", id: "m1", conversationId: "c1" });
  const editor = screen.getByRole("textbox", { name: "Code editor" });
  await userEvent.clear(editor);
  await userEvent.type(editor, "print('hello')");
  await userEvent.click(screen.getByRole("button", { name: "Run Code" }));
  expect(await screen.findByRole("region", { name: "Execution output" })).toHaveTextContent("hello");
  await userEvent.click(screen.getByRole("button", { name: /Clear output/ }));
  expect(screen.queryByLabelText("Execution output")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /Reset/ }));
  expect(editor).toHaveValue("print('original')");
});

test("SQL runner renders a result grid and Save Changes persists editor content", async () => {
  renderCodeViewer({ code: "SELECT 1", language: "sql", id: "m1", conversationId: "c1" });
  const editor = screen.getByRole("textbox", { name: "Code editor" });
  await userEvent.clear(editor);
  await userEvent.type(editor, "SELECT 2");
  await userEvent.click(screen.getByRole("button", { name: "Run SQL" }));
  expect(await screen.findByRole("cell", { name: "2" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /Save/ }));
  expect(executionService.save).toHaveBeenCalledWith("c1", "m1", "SELECT 2");
});

test("AI Edit applies only the approved code returned by the Super Agent", async () => {
  renderCodeViewer({ code: "print('original')", language: "python", id: "m1", conversationId: "c1" });
  await userEvent.click(screen.getByRole("button", { name: "AI Edit" }));
  await userEvent.type(screen.getByLabelText("Describe the change you want"), "Improve the output");
  await userEvent.click(screen.getByRole("button", { name: "Apply edit" }));
  expect(await screen.findByRole("textbox", { name: "Code editor" })).toHaveValue("print('edited')\n");
  expect(executionService.edit).toHaveBeenCalledWith(expect.objectContaining({ conversation_id: "c1", message_id: "m1", instruction: "Improve the output" }));
});
