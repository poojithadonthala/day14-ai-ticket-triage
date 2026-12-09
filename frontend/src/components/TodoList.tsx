import type { TodoTask } from "../types/todos";

type TodoListProps = {
  tasks: readonly TodoTask[];
  onToggleTask: (taskId: number) => void;
  onDeleteTask: (taskId: number) => void;
};

function TodoList({ tasks, onToggleTask, onDeleteTask }: TodoListProps) {
  return (
    <ul>
      {tasks.map((task) => (
        <li key={task.id}>
          <span
            onClick={() => onToggleTask(task.id)}
            style={{
              textDecoration: task.completed ? "line-through" : "none",
              cursor: "pointer",
            }}
          >
            {task.text}
          </span>

          <button type="button" onClick={() => onDeleteTask(task.id)}>
            Delete
          </button>
        </li>
      ))}
    </ul>
  );
}

export default TodoList;
