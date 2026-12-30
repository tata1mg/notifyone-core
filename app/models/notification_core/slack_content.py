class SlackContentModel:

    def __init__(self, slack_content_dict: dict):
        self.id = slack_content_dict['id']
        self.event_id = slack_content_dict['event_id']
        self.content = slack_content_dict['content']
        self.updated_by = slack_content_dict['updated_by']
