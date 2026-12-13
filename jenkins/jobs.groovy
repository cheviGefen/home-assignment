// Job DSL script, run by the seed job.
// Every Jenkins job is defined here as code; none is created by hand in the UI.

final String REPO_URL = 'https://github.com/cheviGefen/home-assignment.git'
final String BRANCH = 'main'
// Read-only GitHub token stored in Jenkins credentials (the repository is private).
final String GITHUB_CREDENTIALS_ID = 'github'

pipelineJob('build-app') {
    description('Tests the docker-lister Flask app, builds its image and pushes it to Docker Hub.')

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
            scriptPath('jenkins/pipelines/build-app.Jenkinsfile')
            lightweight(true)
        }
    }
}
