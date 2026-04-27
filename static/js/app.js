let allCars = [];

// LOAD DATA
fetch("/api/cars")
.then(res => res.json())
.then(data => {
    allCars = data;
    renderCars(data);
    renderDetail();
    renderCart(data);
});

// =====================
// HIỂN THỊ XE
// =====================
function renderCars(cars) {
    let list = document.getElementById("car-list");
    if (!list) return;

    list.innerHTML = "";

    cars.forEach(car => {
        list.innerHTML += `
            <div class="card">
                <img src="${car.image}">
                <h3>${car.name}</h3>
                <p>${car.brand}</p>
                <p>$${car.price}</p>
                <button onclick="viewDetail(${car.id})">Chi tiết</button>
                <button onclick="addToCart(${car.id})">Mua</button>
            </div>
        `;
    });
}

// FILTER
function filterBrand(brand){
    if(brand === "All") renderCars(allCars);
    else renderCars(allCars.filter(c => c.brand === brand));
}

// =====================
// DETAIL
// =====================
function viewDetail(id){
    localStorage.setItem("carId", id);
    window.location = "/detail";
}

function renderDetail(){
    let img = document.getElementById("product-image");
    let name = document.getElementById("product-name");
    let brand = document.getElementById("product-brand");
    let price = document.getElementById("product-price");

    if(!img) return;

    let id = localStorage.getItem("carId");
    let car = allCars.find(c => c.id == id);

    if(!car) return;

    img.src = car.image;
    name.innerText = car.name;
    brand.innerText = car.brand;
    price.innerText = "$" + car.price;
}

// =====================
// CART
// =====================
function addToCart(id){
    let cart = JSON.parse(localStorage.getItem("cart")) || [];

    let item = cart.find(i => i.id === id);
    if(item) item.quantity++;
    else cart.push({id:id, quantity:1});

    localStorage.setItem("cart", JSON.stringify(cart));
    alert("Đã thêm vào giỏ");
}

// =====================
// HIỂN THỊ GIỎ
// =====================
function renderCart(cars){
    let div = document.getElementById("cart");
    let empty = document.querySelector(".cart-empty");

    if(!div) return;

    let cart = JSON.parse(localStorage.getItem("cart")) || [];

    if(cart.length === 0){
        if(empty) empty.style.display = "block";
        div.style.display = "none";
        return;
    }

    if(empty) empty.style.display = "none";
    div.style.display = "block";

    div.innerHTML = "";

    let total = 0;

    cart.forEach(item=>{
        let car = cars.find(c=>c.id==item.id);
        if(!car) return;

        let money = car.price * item.quantity;
        total += money;

        div.innerHTML += `
            <div class="cart-item">
                <h3>${car.name}</h3>
                <p>Số lượng: ${item.quantity}</p>
                <button onclick="increase(${item.id})">+</button>
                <button onclick="decrease(${item.id})">-</button>
                <button onclick="removeItem(${item.id})">Xóa</button>
                <p>$${money}</p>
            </div>
        `;
    });

    div.innerHTML += `
    <h2>Total: $${total}</h2>
    <button onclick="window.location.href='/checkout-page'">Tiến hành thanh toán</button>
`;
}

// =====================
// ACTION CART
// =====================
function increase(id){
    let cart = JSON.parse(localStorage.getItem("cart"));
    cart.find(i=>i.id==id).quantity++;
    localStorage.setItem("cart", JSON.stringify(cart));
    location.reload();
}

function decrease(id){
    let cart = JSON.parse(localStorage.getItem("cart"));
    let item = cart.find(i=>i.id==id);

    if(item.quantity>1) item.quantity--;
    else cart = cart.filter(i=>i.id!=id);

    localStorage.setItem("cart", JSON.stringify(cart));
    location.reload();
}

function removeItem(id){
    let cart = JSON.parse(localStorage.getItem("cart"));
    cart = cart.filter(i=>i.id!=id);
    localStorage.setItem("cart", JSON.stringify(cart));
    location.reload();
}

// =====================
// CHECKOUT
// =====================
function checkout(){
    let cart = JSON.parse(localStorage.getItem("cart")) || [];

    fetch("/checkout", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ cart: cart })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        localStorage.removeItem("cart");
        location.reload();
    });
}
