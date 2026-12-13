// Job DSL script, run by the seed job.
// Every Jenkins job is defined here as code; none is created by hand in the UI.

final String REPO_URL = 'https://github.com/cheviGefen/home-assignment.git'
final String BRANCH = 'main'
// Read-only GitHub token stored in Jenkins credentials (the repository is private).
final String GITHUB_CREDENTIALS_ID = 'github'

// One pipeline job per entry. Each reads jenkins/pipelines/<job name>.Jenkinsfile from this repo.
final Map<String, String> PIPELINE_JOBS = [
    'build-app'       : 'Tests the docker-lister Flask app, builds its image and pushes it to Docker Hub.',
    'build-nginx'     : 'Builds the Nginx reverse-proxy image, checks its config and pushes it to Docker Hub.',
    'integration-test': 'Runs the app and Nginx images from Docker Hub together and verifies a request through the proxy.',
]

PIPELINE_JOBS.each { jobName, jobDescription ->
    pipelineJob(jobName) {
        description(jobDescription)

        definition {
            cpsScm {
                scm {
                    git {
                        remote {
                            url(REPO_URL)
                            credentials(GITHUB_CREDENTIALS_ID)
                        }
                        branch(BRANCH)
                    }
                }
                scriptPath("jenkins/pipelines/${jobName}.Jenkinsfile")
                lightweight(true)
            }
        }
    }
}
