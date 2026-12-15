# bring in Locust's "fake user" type and the marker for things a user does
from locust import HttpUser, task

# one fake visitor; Locust will create as many of these as we ask for
class Visitor(HttpUser):

    # @task marks what each visitor keeps doing, again and again
    @task
    def home(self):
        # open the home page (the heavy one with do_work)
        self.client.get("/")