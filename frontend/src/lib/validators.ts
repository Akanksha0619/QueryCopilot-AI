import { z } from "zod";
import { MAX_INPUT_CHARS } from "./constants";

export const messageSchema = z.string().trim().min(1, "Enter a request.")
  .max(MAX_INPUT_CHARS, `Keep the request under ${MAX_INPUT_CHARS} characters.`);
export const titleSchema = z.string().trim().min(1, "Enter a title.").max(200, "Title is too long.");
