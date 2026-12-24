const field = document.querySelector("#find");
const books = [...document.querySelectorAll("#library .book")];
field.addEventListener("input", () => {
  const words = field.value.toLowerCase().split(/\s+/).filter(Boolean);
  books.forEach(book => { book.hidden = !words.every(word => book.dataset.find.includes(word)); });
});
