const form = document.querySelector("#support");
const input = document.querySelector("#question");
const button = form.querySelector("button");
const result = document.querySelector("#result");
const resultTitle = document.querySelector("#result-title");
const answer = document.querySelector("#answer");
const source = document.querySelector("#source");

let pending;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = input.value.trim();
  if (question.length < 3) {
    result.hidden = false;
    resultTitle.textContent = "سؤال را کامل کنید";
    answer.textContent = "حداقل سه نویسه وارد کنید.";
    source.textContent = "";
    return;
  }

  if (pending?.question !== question) {
    pending = { question, request_id: crypto.randomUUID() };
  }
  button.disabled = true;
  result.hidden = false;
  resultTitle.textContent = "در حال بررسی";
  answer.textContent = "";
  source.textContent = "";
  try {
    const response = await fetch("/api/v1/questions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(pending),
    });
    if (!response.ok) throw new Error("Request failed");
    const data = await response.json();
    if (data.status === "answered") {
      resultTitle.textContent = "پاسخ دستیار";
      answer.textContent = data.answer;
      source.textContent = "منبع · " + data.source.heading + " · " + data.source.ref;
    } else {
      resultTitle.textContent = "ارجاع به کارشناس";
      answer.textContent = data.reason === "model_unavailable"
        ? "دستیار موقتاً در دسترس نیست. درخواست برای بررسی ثبت شد."
        : "پاسخ کافی در اسناد پیدا نشد. درخواست برای بررسی ثبت شد.";
      source.textContent = "کد پیگیری · " + data.ticket_id;
    }
    pending = undefined;
  } catch {
    resultTitle.textContent = "ارتباط با سرویس برقرار نشد";
    answer.textContent = "دوباره تلاش کنید.";
  } finally {
    button.disabled = false;
  }
});
