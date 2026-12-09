import { useState } from "react";
import type { FormEvent } from "react";

type TodoFormProps = {
  onAddTask: (task: string) => void;
};

function TodoForm({ onAddTask }: TodoFormProps) {
  const [task, setTask] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (task.trim() === "") return;

    onAddTask(task.trim());
    setTask("");
  }

  return (
    <form onSubmit={handleSubmit}>
      <input
        type="text"
        placeholder="Enter a task..."
        value={task}
        onChange={(event) => setTask(event.target.value)}
      />
      <button type="submit">Add Task</button>
    </form>
  );
}

export default TodoForm;
