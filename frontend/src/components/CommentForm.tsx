import { useState } from "react";
import type { FormEvent } from "react";
import { getErrorMessage } from "../services/api";
import type { CommentCreateInput } from "../types/tickets";

type CommentFormValues = {
  content: string;
  userId: string;
};

type FieldErrors = Partial<Record<"content" | "userId", string>>;

const INITIAL_VALUES: CommentFormValues = {
  content: "",
  userId: "1",
};

function validateComment(values: CommentFormValues): FieldErrors {
  const errors: FieldErrors = {};
  const content = values.content.trim();
  const userId = Number(values.userId);

  if (!content) {
    errors.content = "Comment content is required.";
  } else if (content.length > 5000) {
    errors.content = "Comment must be 5000 characters or fewer.";
  }

  if (!values.userId.trim() || !Number.isInteger(userId) || userId < 1) {
    errors.userId = "Enter a whole-number user ID of 1 or greater.";
  }

  return errors;
}

type CommentFormProps = {
  onCreate: (input: CommentCreateInput) => Promise<void>;
};

function CommentForm({ onCreate }: CommentFormProps) {
  const [values, setValues] = useState<CommentFormValues>(INITIAL_VALUES);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function updateField<Key extends keyof CommentFormValues>(
    field: Key,
    value: CommentFormValues[Key],
  ) {
    setValues((current) => ({ ...current, [field]: value }));
    setFieldErrors((current) => {
      if (!current[field]) {
        return current;
      }

      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const errors = validateComment(values);
    setFieldErrors(errors);

    if (Object.keys(errors).length > 0) {
      setFormError("");
      return;
    }

    setSubmitting(true);
    setFormError("");

    try {
      await onCreate({
        content: values.content.trim(),
        user_id: Number(values.userId),
      });
      setValues((current) => ({ ...INITIAL_VALUES, userId: current.userId }));
    } catch (error) {
      setFormError(getErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="ticket-form comment-form" onSubmit={handleSubmit} noValidate>
      <div className="form-grid">
        <div className="field field--full">
          <label htmlFor="comment-content">Comment</label>
          <textarea
            id="comment-content"
            name="content"
            rows={3}
            value={values.content}
            onChange={(event) => updateField("content", event.target.value)}
            placeholder="Add an update or reply for this ticket."
            maxLength={5000}
            required
            aria-invalid={Boolean(fieldErrors.content)}
            aria-describedby={
              fieldErrors.content ? "comment-content-error" : undefined
            }
          />
          {fieldErrors.content && (
            <p className="field__error" id="comment-content-error">
              {fieldErrors.content}
            </p>
          )}
        </div>

        <div className="field">
          <label htmlFor="comment-user">User ID</label>
          <input
            id="comment-user"
            name="user_id"
            type="number"
            min="1"
            step="1"
            value={values.userId}
            onChange={(event) => updateField("userId", event.target.value)}
            aria-invalid={Boolean(fieldErrors.userId)}
            aria-describedby={
              fieldErrors.userId
                ? "comment-user-hint comment-user-error"
                : "comment-user-hint"
            }
            required
          />
          <p className="field__hint" id="comment-user-hint">
            The FastAPI user posting this comment.
          </p>
          {fieldErrors.userId && (
            <p className="field__error" id="comment-user-error">
              {fieldErrors.userId}
            </p>
          )}
        </div>
      </div>

      {formError && (
        <p className="alert alert--error" role="alert">
          {formError}
        </p>
      )}

      <div className="form-actions">
        <button
          className="button button--primary"
          type="submit"
          disabled={submitting}
        >
          {submitting ? "Adding comment..." : "Add comment"}
        </button>
      </div>
    </form>
  );
}

export default CommentForm;
