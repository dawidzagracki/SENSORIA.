import { announcementText } from "./site-config";

export function AnnouncementBar() {
  // Phones show only the first message so the bar stays one line; wider screens show all.
  const [first, ...rest] = announcementText.split(" · ");
  return (
    <aside className="bg-ink px-4 py-2 text-center font-interface text-caption text-surface">
      {first}
      {rest.map((part) => (
        <span className="hidden md:inline" key={part}>
          {" · "}
          {part}
        </span>
      ))}
    </aside>
  );
}
