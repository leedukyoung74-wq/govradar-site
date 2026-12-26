import { staff } from "../_staff.js";
import { review } from "../_staff_pages.js";
export const onRequest = staff(review);
