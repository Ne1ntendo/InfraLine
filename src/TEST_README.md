\# Cách test từng test case

&#x20;--- python manage.py test --pattern="test\_\*.py" -k test\_tc01 --keepdb -v 2



\# Cách test toàn bộ test case

&#x20;--- python manage.py test -k test\_tc -v 2



\# Cách test toàn bộ hệ thống, bao gồm unit testing và test case

&#x20;--- python manage.py test -v 2

