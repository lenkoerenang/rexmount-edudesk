from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from academics import views as academics_views
from fees import views as fees_views
from school import views as school_views

admin.site.site_header = "EduDesk administration"
admin.site.site_title = "EduDesk"

urlpatterns = [
    path("", fees_views.dashboard, name="dashboard"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("learners/", school_views.student_list, name="student_list"),
    path("learners/add/", school_views.student_create, name="student_create"),
    path("learners/import/", school_views.student_import, name="student_import"),
    path("learners/import/template.csv", school_views.import_template, name="import_template"),
    path("learners/<int:pk>/", school_views.student_detail, name="student_detail"),
    path("learners/<int:pk>/edit/", school_views.student_update, name="student_update"),
    path("learners/<int:student_pk>/pay/", fees_views.payment_create, name="payment_create_for"),
    path("payments/", fees_views.payment_list, name="payment_list"),
    path("payments/new/", fees_views.payment_create, name="payment_create"),
    path("payments/<int:pk>/receipt/", fees_views.receipt, name="receipt"),
    path("arrears/", fees_views.arrears, name="arrears"),
    path("teaching/", academics_views.my_classes, name="my_classes"),
    path("teaching/class/<int:pk>/", academics_views.class_detail, name="class_detail"),
    path("teaching/class/<int:pk>/assessment/new/", academics_views.assessment_create, name="assessment_create"),
    path("teaching/class/<int:pk>/assignment/new/", academics_views.homework_create, name="homework_create"),
    path("teaching/assessment/<int:pk>/marks/", academics_views.marks_entry, name="marks_entry"),
    path("admin/", admin.site.urls),
]
