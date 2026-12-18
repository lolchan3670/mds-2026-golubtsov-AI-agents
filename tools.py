def find_courses(query):
    with open("shop/courses.md", encoding="utf-8") as file:
        courses = file.read().split("\n## ")[2:]

    results = []
    for course in courses:
        name = course.split("\n")[0]
        if query.strip().lower() in name.lower():
            results.append(course.strip())
    return results
