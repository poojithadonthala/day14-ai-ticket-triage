import { memo } from "react";
import type { Comment, User } from "../types/tickets";
import { formatDateTime } from "../utils/tickets";

type CommentListProps = {
  comments: readonly Comment[];
  usersById: Record<number, User>;
  loading: boolean;
  error: string;
  onRetry: () => void;
};

function CommentList({
  comments,
  usersById,
  loading,
  error,
  onRetry,
}: CommentListProps) {
  if (loading) {
    return (
      <div className="state state--loading state--compact" role="status">
        <span className="spinner" aria-hidden="true" />
        <p>Loading comments...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="state state--error state--compact">
        <p className="state__title" role="alert">
          Comments could not be loaded.
        </p>
        <p>{error}</p>
        <button className="button button--primary" type="button" onClick={onRetry}>
          Try again
        </button>
      </div>
    );
  }

  if (comments.length === 0) {
    return (
      <p className="state state--empty state--compact" role="status">
        No comments yet. Add the first comment below.
      </p>
    );
  }

  return (
    <ul className="comment-list" aria-label="Ticket comments">
      {comments.map((comment) => {
        const author = usersById[comment.user_id];
        const authorName = author ? author.name : `User #${comment.user_id}`;

        return (
          <li key={comment.id}>
            <article className="comment" aria-labelledby={`comment-author-${comment.id}`}>
              <header className="comment__header">
                <h3 className="comment__author" id={`comment-author-${comment.id}`}>
                  {authorName}
                </h3>
                <p className="comment__meta">
                  {author && <span>{author.email} · </span>}
                  <time dateTime={comment.created_at}>
                    {formatDateTime(comment.created_at)}
                  </time>
                </p>
              </header>
              <p className="comment__content">{comment.content}</p>
            </article>
          </li>
        );
      })}
    </ul>
  );
}

export default memo(CommentList);
