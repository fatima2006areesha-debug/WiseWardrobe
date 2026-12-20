from django.urls import path
from django.contrib.auth import views as av
from . import views as v
urlpatterns = [
    path("", v.home, name="home"),
    path("register/", v.register, name="register"),
    path("login/", av.LoginView.as_view(template_name="wardrobe/login.html"), name="login"),
    path("logout/", av.LogoutView.as_view(), name="logout"),
    path("wardrobe/", v.wardrobe, name="wardrobe"),
    path("upload/", v.upload, name="upload"),
    path("recolor/", v.recolor, name="recolor"),
    path("review/", v.review, name="review"),
    path("item/<int:pk>/edit/", v.item_edit, name="item_edit"),
    path("item/<int:pk>/delete/", v.item_delete, name="item_delete"),
    path("stylist/", v.stylist, name="stylist"),
    path("outfit/<int:pk>/", v.outfit_detail, name="outfit"),
    path("outfit/<int:pk>/another/", v.outfit_another, name="outfit_another"),
    path("outfit/<int:pk>/save/", v.outfit_save, name="outfit_save"),
    path("outfit/<int:pk>/rate/", v.outfit_rate, name="outfit_rate"),
    path("saved/", v.saved, name="saved"),
]
