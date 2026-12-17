import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import ProfileImageUpload from "./ProfileImageUpload";

afterEach(() => vi.restoreAllMocks());

it("aborts pending reads on replacement and unmount", () => {
  const abort = vi.spyOn(FileReader.prototype, "abort");
  const { unmount } = render(
    <QueryClientProvider client={new QueryClient()}>
      <ProfileImageUpload />
    </QueryClientProvider>,
  );
  const input = screen.getByLabelText("Upload");
  const select = (name: string) => {
    const file = new File(["photo"], name, { type: "image/png" });
    fireEvent.change(input, { target: { files: { item: () => file } } });
  };

  select("first.png");
  select("second.png");
  expect(abort).toHaveBeenCalledTimes(1);
  unmount();
  expect(abort).toHaveBeenCalledTimes(2);
});
